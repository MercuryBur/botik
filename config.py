# Configuration file for the Manicure Bot
import os
from dotenv import load_dotenv

# first attempt to load .env from project root
load_dotenv()

# if token still missing, try loading from utils directory in case .env was misplaced
if not os.getenv("BOT_TOKEN"):
    root_dir = os.path.dirname(os.path.abspath(__file__))
    alt_path = os.path.join(root_dir, "utils", ".env")
    if os.path.exists(alt_path):
        load_dotenv(dotenv_path=alt_path)

# Telegram Bot Token
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

def _safe_int_env(name: str, default: int = 0) -> int:
    """Parse int env var safely and fall back to default for placeholders."""
    value = os.getenv(name, str(default))
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

# Administrator ID (single admin)
ADMIN_ID = _safe_int_env("ADMIN_ID", 0)

# Channel for schedule updates
CHANNEL_ID = os.getenv("CHANNEL_ID", "YOUR_CHANNEL_ID_HERE")
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/your_channel")

# Database
DATABASE_PATH = "manicure_bot.db"

# Working hours
WORKING_HOURS = ["10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00", "18:00"]

# Reminder time (in hours before appointment)
REMINDER_HOURS = 24

# Price list (used for prices button)
PRICES = {
    "Френч": "1000₽",
    "Квадрат": "500₽"
}

# Salon information for booking messages
SALON_ADDRESS = os.getenv("SALON_ADDRESS", "randla 12-1")
SALON_PHONE = os.getenv("SALON_PHONE", "+37256962447")
