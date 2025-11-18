import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from .env file
load_dotenv()

# Bot token from environment variables
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Database configuration
DATABASE_URL = 'sqlite:///reminders.db'

# Timezone for scheduler
TIMEZONE = 'Europe/Moscow'

# Admin user ID (optional, for admin commands)
ADMIN_IDS = [int(id_.strip()) for id_ in os.getenv('ADMIN_IDS', '').split(',') if id_.strip().isdigit()]

# Logging configuration
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_LEVEL = 'INFO'
