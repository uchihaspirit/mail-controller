
import os
import logging
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)
from aiohttp import web

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN")
PORT = int(os.getenv("PORT", "10000"))

ADMIN_IDS = {
    123456789,
    987654321
}

recipients = set()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ دسترسی ندارید.")
        return

    keyboard = [
        ["📧 مدیریت ایمیل‌ها"],
        ["👥 مدیریت گیرندگان"],
        ["📝 ساخت پیام"],
        ["📊 گزارش‌ها"]
    ]

    menu = ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True
    )

    await update.message.reply_text(
        "Mail Controller فعال است.",
        reply_markup=menu
    )

async def add_recipient(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return

    if not context.args:
        await update.message.reply_text(
            "استفاده: /addrecipient email@example.com"
        )
        return

    email = context.args[0].strip()

    if "@" not in email or "." not in email:
        await update.message.reply_text("آدرس ایمیل معتبر نیست.")
        return

    recipients.add(email.lower())

    await update.message.reply_text(
        f"گیرنده ثبت شد: {email}"
    )

async def list_recipients(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return

    if not recipients:
        await update.message.reply_text("هنوز گیرنده‌ای ثبت نشده.")
        return

    await update.message.reply_text(
        "\n".join(sorted(recipients))
    )

async def health(request):
    return web.Response(text="Mail Controller is running")

async def main():
    if not TOKEN:
        raise ValueError("BOT_TOKEN تنظیم نشده است")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addrecipient", add_recipient))
    app.add_handler(CommandHandler("recipients", list_recipients))

    await app.initialize()
    await app.start()

    await app.updater.start_polling()

    web_app = web.Application()
    web_app.router.add_get("/", health)

    runner = web.AppRunner(web_app)
    await runner.setup()

    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    import asyncio
    await asyncio.Event().wait()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
    
