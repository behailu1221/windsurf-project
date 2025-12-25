import os
from dotenv import load_dotenv

load_dotenv()


def _get_int_env(name: str):
    v = os.getenv(name)
    if v is None or v.strip() == "":
        return None
    try:
        return int(v)
    except ValueError:
        return None

# Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
ADMIN_CHAT_ID = _get_int_env('ADMIN_CHAT_ID')
DB_PATH = 'telegram_bot.db'

# Channel Settings
CONFESS_CHANNEL_ID = _get_int_env('CONFESS_CHANNEL_ID')
COMMENT_CHANNEL_ID = _get_int_env('COMMENT_CHANNEL_ID')

# Bot Settings
MAX_COMMENT_LENGTH = 500
MAX_CONFESSION_LENGTH = 1000
MAX_USERNAME_LENGTH = 32
ANONYMOUS_USERNAME = "Anonymous"

# Branding
CHANNEL_NAME = "DDU CONFESSION"

BOT_LINK = "https://t.me/dduconfession2bot"

# Bot Commands
COMMANDS = {
    'start': 'Start the bot and register',
    'profile': 'View your profile',
    'confess': 'Post an anonymous confession',
    'rules': 'View community rules',
    'about': 'About this bot',
    'contact': 'Contact admin',
    'help': 'Show help message',
    'my_comments': 'View your comments',
    'my_confessions': 'View your confessions'
}
