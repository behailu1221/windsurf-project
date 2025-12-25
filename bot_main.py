import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters
from database import Database
from config import TELEGRAM_BOT_TOKEN
from handlers import (
    start_command, profile_command, comment_command, confess_command,
    rules_command, about_command, contact_command, help_command,
    my_comments_command, my_confessions_command, handle_message,
    handle_callback_query, view_comment_command, view_confession_command,
    menu_command, chat_command, stopchat_command
)
from admin import admin_command, approve_comment, approve_confession, view_pending, reply

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def main():
    db = Database()
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing. Set it in your environment or .env file.")
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # User commands
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("menu", menu_command))
    application.add_handler(CommandHandler("profile", profile_command))
    application.add_handler(CommandHandler("confess", confess_command))
    application.add_handler(CommandHandler("chat", chat_command))
    application.add_handler(CommandHandler("stopchat", stopchat_command))
    application.add_handler(CommandHandler("rules", rules_command))
    application.add_handler(CommandHandler("about", about_command))
    application.add_handler(CommandHandler("contact", contact_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("my_comments", my_comments_command))
    application.add_handler(CommandHandler("my_confessions", my_confessions_command))
    application.add_handler(CommandHandler("view_comment", view_comment_command))
    application.add_handler(CommandHandler("view_confession", view_confession_command))
    
    # Admin commands
    application.add_handler(CommandHandler("admin", admin_command))
    application.add_handler(CommandHandler("approve_comment", approve_comment))
    application.add_handler(CommandHandler("approve_confession", approve_confession))
    application.add_handler(CommandHandler("pending", view_pending))
    application.add_handler(CommandHandler("reply", reply))
    
    # Message handlers
    application.add_handler(MessageHandler(filters.Regex("^🧭 Menu$"), menu_command))
    application.add_handler(MessageHandler(filters.Regex("^👤 Profile$"), profile_command))
    application.add_handler(MessageHandler(filters.Regex("^🤫 Confess$"), confess_command))
    application.add_handler(MessageHandler(filters.Regex("^🆘 Contact Admin$"), contact_command))
    application.add_handler(MessageHandler(filters.Regex("^📜 Rules$"), rules_command))
    application.add_handler(MessageHandler(filters.Regex("^ℹ️ About$"), about_command))
    application.add_handler(MessageHandler(filters.Regex("^💌 Chat$"), chat_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(handle_callback_query))
    
    print("Bot is starting...")
    application.run_polling()

if __name__ == '__main__':
    main()
