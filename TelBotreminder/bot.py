import logging
import os
from datetime import datetime

from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

from config import BOT_TOKEN, TIMEZONE, LOG_LEVEL, LOG_FORMAT
from handlers.commands import setup_handlers

# Configure logging
logging.basicConfig(
    format=LOG_FORMAT,
    level=getattr(logging, LOG_LEVEL)
)
logger = logging.getLogger(__name__)

# Enable logging for HTTP requests (optional)
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('apscheduler').setLevel(logging.WARNING)

def main() -> None:
    """Start the bot."""
    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Set up handlers
    setup_handlers(application)
    
    # Start the Bot
    logger.info("Starting bot...")
    
    # Run the bot until the user presses Ctrl-C
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    # Check if BOT_TOKEN is set
    if not BOT_TOKEN:
        logger.error("Error: BOT_TOKEN environment variable is not set.")
        logger.info("Please create a .env file with your bot token like this:")
        logger.info("BOT_TOKEN=your_bot_token_here")
        exit(1)
    
    try:
        main()
    except Exception as e:
        logger.exception(f"An error occurred: {e}")
        raise
