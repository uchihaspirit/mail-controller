
import os
import re
import asyncio
import logging
import smtplib
import aiosqlite

from email.message import EmailMessage
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = {
    123456789,  # آیدی عددی خودت
}

DB = "mail_controller.db"

MENU = ReplyKeyboardMarkup(
    [
        ["📧 مدیریت ایمیل‌ها"],
        ["👥 مدیریت گیرندگان"],
        ["📊 گزارش‌ها"],
    ],
    resize_keyboard=True
)

async def init_db():
    async with aiosqlite.connect(DB) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                email TEXT PRIMARY KEY,
                app_password TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS recipients (
                email TEXT PRIMARY KEY
            )
        """)
        await db.commit()

def is_admin(update):
    return (
        update.effective_user
        and update.effective_user.id in ADMIN_IDS
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("⛔ دسترسی ندارید.")
        return

    await update.message.reply_text(
        "به Mail Controller خوش آمدی.",
        reply_markup=MENU
    )

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    text = update.message.text

    if text == "📧 مدیریت ایمیل‌ها":
        keyboard = ReplyKeyboardMarkup(
            [
                ["➕ افزودن جیمیل"],
                ["📋 حساب‌های ثبت‌شده"],
                ["🗑 حذف حساب"],
                ["🔙 بازگشت"],
            ],
            resize_keyboard=True
        )
        await update.message.reply_text(
            "مدیریت حساب‌های جیمیل:",
            reply_markup=keyboard
        )

    elif text == "👥 مدیریت گیرندگان":
        await update.message.reply_text(
            "برای افزودن گیرنده:\n/addrecipient email@example.com\n"
            "برای مشاهده:\n/recipients"
        )

    elif text == "➕ افزودن جیمیل":
        context.user_data["step"] = "email"
        await update.message.reply_text(
            "آدرس جیمیل را بفرست:",
            reply_markup=ReplyKeyboardRemove()
        )

    elif text == "📋 حساب‌های ثبت‌شده":
        async with aiosqlite.connect(DB) as db:
            cursor = await db.execute(
                "SELECT email FROM accounts"
            )
            rows = await cursor.fetchall()

        result = "\n".join(row[0] for row in rows)
        await update.message.reply_text(
            result or "هنوز حسابی ثبت نشده.",
            reply_markup=MENU
        )

    elif text == "🗑 حذف حساب":
        context.user_data["step"] = "delete"
        await update.message.reply_text("آدرس جیمیل موردنظر را بفرست.")

    elif text == "🔙 بازگشت":
        context.user_data.clear()
        await update.message.reply_text(
            "منوی اصلی",
            reply_markup=MENU
        )

async def add_account(update, context):
    if not is_admin(update):
        return

    step = context.user_data.get("step")
    value = update.message.text.strip()

    if step == "email":
        if not re.fullmatch(r"[^@\s]+@gmail\.com", value, re.I):
            await update.message.reply_text("آدرس جیمیل معتبر نیست.")
            return

        context.user_data["new_email"] = value.lower()
        context.user_data["step"] = "password"

        await update.message.reply_text(
            "حالا App Password جیمیل را بفرست.\n"
            "رمز اصلی حساب را وارد نکن."
        )

    elif step == "password":
        email = context.user_data.get("new_email")
        password = value.replace(" ", "")

        if len(password) != 16:
            await update.message.reply_text(
                "App Password باید ۱۶ کاراکتر باشد. دوباره بفرست."
            )
            return

        # اعتبارسنجی اتصال SMTP پیش از ذخیره
        try:
            def test_smtp():
                with smtplib.SMTP_SSL(
                    "smtp.gmail.com", 465, timeout=15
                ) as server:
                    server.login(email, password)

            await asyncio.to_thread(test_smtp)

            async with aiosqlite.connect(DB) as db:
                await db.execute(
                    "INSERT OR REPLACE INTO accounts VALUES (?, ?)",
                    (email, password)
                )
                await db.commit()

            await update.message.reply_text(
                "✅ حساب جیمیل با موفقیت اضافه شد.",
                reply_markup=MENU
            )

        except Exception:
            await update.message.reply_text(
                "اتصال برقرار نشد. تنظیمات App Password را بررسی کن.",
                reply_markup=MENU
            )

        finally:
            context.user_data.clear()

    elif step == "delete":
        async with aiosqlite.connect(DB) as db:
            await db.execute(
                "DELETE FROM accounts WHERE email = ?",
                (value.lower(),)
            )
            await db.commit()

        context.user_data.clear()
        await update.message.reply_text(
            "درخواست حذف انجام شد.",
            reply_markup=MENU
        )

async def add_recipient(update, context):
    if not is_admin(update):
        return

    if not context.args:
        await update.message.reply_text(
            "استفاده: /addrecipient email@example.com"
        )
        return

    email = context.args[0].lower()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        await update.message.reply_text("ایمیل معتبر نیست.")
        return

    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT OR IGNORE INTO recipients VALUES (?)",
            (email,)
        )
        await db.commit()

    await update.message.reply_text("✅ گیرنده ثبت شد.")

async def recipients(update, context):
    if not is_admin(update):
        return

    async with aiosqlite.connect(DB) as db:
        cursor = await db.execute(
            "SELECT email FROM recipients"
        )
        rows = await cursor.fetchall()

    await update.message.reply_text(
        "\n".join(row[0] for row in rows)
        if rows else "گیرنده‌ای ثبت نشده."
    )

async def health(request):
    from aiohttp import web
    return web.Response(text="Mail Controller is running")

async def main():
    if not TOKEN:
        raise ValueError("BOT_TOKEN تنظیم نشده است")

    await init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addrecipient", add_recipient))
    app.add_handler(CommandHandler("recipients", recipients))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            menu
        )
    )
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            add_account
        ),
        group=1
    )

    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    from aiohttp import web
    web_app = web.Application()
    web_app.router.add_get("/", health)

    runner = web.AppRunner(web_app)
    await runner.setup()

    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
    
