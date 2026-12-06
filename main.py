
import os
import sqlite3
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8506248666
DB = "madeline.db"

# ---------- DATABASE ----------

def setup_db():
    with sqlite3.connect(DB) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                points INTEGER DEFAULT 0
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS vouches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                details TEXT,
                points INTEGER,
                date TEXT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                details TEXT,
                status TEXT DEFAULT 'Pending'
            )
        """)

# ---------- MENUS ----------

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📋 FORMAT", callback_data="format")],
        [InlineKeyboardButton("🌹 VOUCH HERE", callback_data="vouch")],
        [
            InlineKeyboardButton("📦 ORDER QUEUE", callback_data="orders"),
            InlineKeyboardButton("🏆 MY POINTS", callback_data="points")
        ],
        [InlineKeyboardButton("🔎 TRACKER", callback_data="tracker")],
        [InlineKeyboardButton("👑 ADMIN PANEL", callback_data="admin")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💜 WELCOME TO MADELINE CHECK BOT!\n\n"
        "Choose an option below:",
        reply_markup=main_menu()
    )

# ---------- BUTTONS ----------

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    uid = query.from_user.id
    username = query.from_user.username or "No username"

    with sqlite3.connect(DB) as con:
        con.execute(
            "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
            (uid, username)
        )
        con.execute(
            "UPDATE users SET username=? WHERE user_id=?",
            (username, uid)
        )

        if query.data == "format":
            await query.message.reply_text(
                "📋 VOUCH FORMAT\n\n"
                "Buyer:\n"
                "Seller:\n"
                "Item/Service:\n"
                "Feedback:\n"
                "Screenshot: Yes/No"
            )

        elif query.data == "vouch":
            context.user_data["awaiting_vouch"] = True
            await query.message.reply_text(
                "🌹 Send your vouch details.\n"
                "Example: Buyer | Seller | Service | With SS"
            )

        elif query.data == "points":
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?",
                (uid,)
            ).fetchone()
            points = row[0] if row else 0
            await query.message.reply_text(
                f"🏆 Your Vouch Points: {points}"
            )

        elif query.data == "orders":
            rows = con.execute(
                "SELECT id, details, status FROM orders WHERE user_id=?",
                (uid,)
            ).fetchall()
            if not rows:
                await query.message.reply_text("📦 No orders yet.")
            else:
                message = "\n".join(
                    f"#{r[0]} - {r[1]} ({r[2]})" for r in rows
                )
                await query.message.reply_text("📦 YOUR ORDERS\n" + message)

        elif query.data == "tracker":
            total = con.execute(
                "SELECT COUNT(*) FROM vouches WHERE user_id=?",
                (uid,)
            ).fetchone()[0]
            await query.message.reply_text(
                f"🔎 Your total recorded vouches: {total}"
            )

        elif query.data == "admin":
            if uid != ADMIN_ID:
                await query.message.reply_text("⛔ Admin only.")
            else:
                await query.message.reply_text(
                    "👑 MADELINE ADMIN PANEL\n\n"
                    "/stats - View bot statistics\n"
                    "/addpoints USER_ID POINTS\n"
                    "/addorder USER_ID DETAILS\n"
                    "/orders - View all orders"
                )

# ---------- VOUCH SUBMISSION ----------

async def receive_vouch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_vouch"):
        return

    uid = update.effective_user.id
    username = update.effective_user.username or "No username"
    details = update.message.text or ""

    has_ss = "with ss" in details.lower() or "with screenshot" in details.lower()
    points = 2 if has_ss else 1

    with sqlite3.connect(DB) as con:
        con.execute(
            "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
            (uid, username)
        )
        con.execute(
            "UPDATE users SET points=points+? WHERE user_id=?",
            (points, uid)
        )
        con.execute(
            "INSERT INTO vouches (user_id, details, points, date) VALUES (?, ?, ?, ?)",
            (uid, details, points, datetime.now().isoformat())
        )

    context.user_data["awaiting_vouch"] = False

    await update.message.reply_text(
        f"💜 VOUCH RECORDED!\n\n"
        f"Added {points} vouch point(s).\n"
        f"User: @{username}"
    )

# ---------- ADMIN COMMANDS ----------

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    with sqlite3.connect(DB) as con:
        users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        vouches = con.execute("SELECT COUNT(*) FROM vouches").fetchone()[0]
        orders = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]

    await update.message.reply_text(
        f"👑 MADELINE STATISTICS\n\n"
        f"Users: {users}\n"
        f"Vouches: {vouches}\n"
        f"Orders: {orders}"
    )

async def addpoints(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    try:
        uid = int(context.args[0])
        amount = int(context.args[1])
        if amount <= 0:
            raise ValueError()

        with sqlite3.connect(DB) as con:
            con.execute(
                "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
                (uid,)
            )
            con.execute(
                "UPDATE users SET points=points+? WHERE user_id=?",
                (amount, uid)
            )

        await update.message.reply_text("💜 Points successfully added!")
    except (ValueError, IndexError):
        await update.message.reply_text(
            "Usage: /addpoints USER_ID POINTS"
        )

async def addorder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    try:
        uid = int(context.args[0])
        details = " ".join(context.args[1:])
        if not details:
            raise ValueError()

        with sqlite3.connect(DB) as con:
            con.execute(
                "INSERT INTO orders (user_id, details) VALUES (?, ?)",
                (uid, details)
            )

        await update.message.reply_text("📦 Order added!")
    except (ValueError, IndexError):
        await update.message.reply_text(
            "Usage: /addorder USER_ID DETAILS"
        )

async def all_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    with sqlite3.connect(DB) as con:
        rows = con.execute(
            "SELECT id, user_id, details, status FROM orders ORDER BY id DESC"
        ).fetchall()

    if not rows:
        await update.message.reply_text("No orders yet.")
        return

    result = "\n".join(
        f"#{r[0]} | User {r[1]} | {r[2]} | {r[3]}"
        for r in rows
    )
    await update.message.reply_text("📦 ALL ORDERS\n\n" + result[:4000])

# ---------- RUN BOT ----------

def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is missing!")

    setup_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("addpoints", addpoints))
    app.add_handler(CommandHandler("addorder", addorder))
    app.add_handler(CommandHandler("orders", all_orders))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        receive_vouch
    ))

    print("MADELINE CHECK BOT is running!")
    app.run_polling()

if __name__ == "__main__":
    main()

