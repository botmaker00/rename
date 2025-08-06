import os
import time
from telegram import Update, InputFile
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters, ConversationHandler
)
from telegram.constants import ChatAction

BOT_TOKEN = os.getenv("BOT_TOKEN")
ASK_NEW_NAME = 1

user_file_info = {}

# Basic NSFW keywords
NSFW_KEYWORDS = ["nude", "sex", "xxx", "porn", "boobs", "nsfw", "18+", "ass", "hentai", "hot"]

def is_nsfw(filename: str) -> bool:
    lower_name = filename.lower()
    return any(word in lower_name for word in NSFW_KEYWORDS)

def progress_bar(current, total, bar_length=20):
    percent = float(current) / total
    bar = "█" * int(bar_length * percent) + '-' * (bar_length - int(bar_length * percent))
    return f"[{bar}] {int(percent * 100)}%"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 Send me a file to rename it!")

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    doc = update.message.document or update.message.video or update.message.audio
    if not doc:
        await update.message.reply_text("❌ Unsupported file type.")
        return

    if is_nsfw(doc.file_name):
        await update.message.reply_text("🚫 NSFW content is not allowed.")
        return

    file_id = doc.file_id
    file_name = doc.file_name

    user_file_info[update.effective_user.id] = {
        "file_id": file_id,
        "file_name": file_name,
        "file_size": doc.file_size
    }

    await update.message.reply_text(
        f"📂 Original Filename: {file_name}\n\n📝 Send me the new filename (with extension)",
        parse_mode="Markdown"
    )
    return ASK_NEW_NAME

async def rename_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    new_filename = update.message.text
    user_id = update.effective_user.id

    if user_id not in user_file_info:
        await update.message.reply_text("❌ No file found. Please send a file first.")
        return ConversationHandler.END

    if is_nsfw(new_filename):
        await update.message.reply_text("🚫 NSFW filenames are not allowed.")
        return ConversationHandler.END

    await update.message.reply_text("⏬ Downloading file...")

    file_id = user_file_info[user_id]['file_id']
    file_size = user_file_info[user_id]['file_size']
    file = await context.bot.get_file(file_id)
    file_path = f"/tmp/{new_filename}"

    # Download with fake progress bar (Telegram doesn’t support true live progress)
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.UPLOAD_DOCUMENT)
    with open(file_path, 'wb') as f:
        chunk_size = 1024 * 1024
        downloaded = 0
        stream = await file.download_as_bytearray()
        for i in range(0, len(stream), chunk_size):
            chunk = stream[i:i+chunk_size]
            f.write(chunk)
            downloaded += len(chunk)
            if i % (chunk_size * 3) == 0:  # update every 3MB
                await update.message.reply_text(progress_bar(downloaded, file_size))

    await update.message.reply_text("⏫ Uploading renamed file...")

    await update.message.reply_document(
        document=InputFile(file_path),
        filename=new_filename,
        caption="✅ File renamed successfully!"
    )

    os.remove(file_path)
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Rename cancelled.")
    return ConversationHandler.END

if name == "main":
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Document.ALL | filters.Video.ALL | filters.Audio.ALL, handle_file)],
        states={
            ASK_NEW_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, rename_file)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv_handler)

    print("🚀 Bot is running...")
    app.run_polling()
