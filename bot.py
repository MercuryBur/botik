# Main bot file
import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from config import BOT_TOKEN
from database.db import db
from handlers import user, admin
from handlers.scheduler import start_scheduler, stop_scheduler, restore_reminders

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize bot and dispatcher
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Include routers
dp.include_router(user.router)
dp.include_router(admin.router)

async def on_startup():
    """Execute on bot startup"""
    logger.info("Bot is starting...")
    
    # Initialize database
    await db.init_db()
    logger.info("Database initialized")
    
    # Start scheduler
    start_scheduler(bot)
    
    # Restore reminders from database
    await restore_reminders(bot)
    logger.info("Reminders restored")

async def on_shutdown():
    """Execute on bot shutdown"""
    logger.info("Bot is shutting down...")
    stop_scheduler()
    await bot.session.close()

async def main():
    """Main function"""
    try:
        await on_startup()
        
        # Start polling
        logger.info("Starting polling...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await on_shutdown()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
