# Scheduler for reminders using APScheduler
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
from config import REMINDER_HOURS, CHANNEL_ID
from database.db import db
import logging

# Initialize scheduler
scheduler = AsyncIOScheduler()

async def schedule_reminder(bot, user_id: int, booking_date: str, booking_time: str):
    """Schedule a reminder for a booking"""
    try:
        # Parse date and time
        date_obj = datetime.strptime(f"{booking_date} {booking_time}", "%d.%m.%Y %H:%M")
        reminder_time = date_obj - timedelta(hours=REMINDER_HOURS)
        
        # Check if reminder time is in the future
        if reminder_time <= datetime.now():
            logging.info(f"Reminder time is in the past for user {user_id}, skipping")
            return
        
        # Get booking ID
        booking = await db.get_user_booking(user_id)
        if not booking:
            return
        
        booking_id = booking[0]
        
        # Add reminder to database
        await db.add_reminder(user_id, booking_id, reminder_time)
        
        # Schedule the reminder task
        scheduler.add_job(
            send_reminder,
            DateTrigger(run_date=reminder_time),
            args=(bot, user_id, booking_time),
            id=f"reminder_{user_id}_{booking_id}",
            replace_existing=True
        )
        
        logging.info(f"Reminder scheduled for user {user_id} at {reminder_time}")
    except Exception as e:
        logging.error(f"Error scheduling reminder: {e}")

async def send_reminder(bot, user_id: int, booking_time: str):
    """Send reminder message to user"""
    try:
        message = (
            f"🔔 <b>Напоминание</b>\n\n"
            f"Напоминаем, что вы записаны на наращивание ресниц завтра в <b>{booking_time}</b>.\n\n"
            f"Ждём вас 💅"
        )
        
        await bot.send_message(user_id, message, parse_mode="HTML")
        
        # Mark reminder as sent in database
        # We'll need to find the reminder by user_id
        logging.info(f"Reminder sent to user {user_id}")
    except Exception as e:
        logging.error(f"Error sending reminder to user {user_id}: {e}")

async def cancel_reminder(user_id: int):
    """Cancel scheduled reminder for a user"""
    try:
        # Find and remove all jobs for this user
        jobs_to_remove = [job.id for job in scheduler.get_jobs() if f"reminder_{user_id}" in job.id]
        for job_id in jobs_to_remove:
            scheduler.remove_job(job_id)
        
        logging.info(f"Reminder cancelled for user {user_id}")
    except Exception as e:
        logging.error(f"Error cancelling reminder: {e}")

async def restore_reminders(bot):
    """Restore reminders from database on bot startup"""
    try:
        bookings = await db.get_active_bookings_for_reminders()
        
        for booking_id, user_id, date, time in bookings:
            await schedule_reminder(bot, user_id, date, time)
        
        logging.info(f"Restored {len(bookings)} reminders from database")
    except Exception as e:
        logging.error(f"Error restoring reminders: {e}")

async def send_channel_promo(bot):
    """Send promo post to Telegram channel."""
    if not CHANNEL_ID or CHANNEL_ID == "YOUR_CHANNEL_ID_HERE":
        logging.warning("CHANNEL_ID is not configured, skipping channel promo")
        return
    try:
        message = (
            "💅 <b>Напоминание</b>\n\n"
            "Свободны окна на маникюр.\n"
            "Записывайтесь через бота, пока есть удобное время ✨"
        )
        await bot.send_message(CHANNEL_ID, message, parse_mode="HTML")
        logging.info("Channel promo message sent")
    except Exception as e:
        logging.error(f"Error sending channel promo: {e}")

def start_scheduler(bot):
    """Start the scheduler"""
    if not scheduler.running:
        scheduler.start()
        logging.info("Scheduler started")
    scheduler.add_job(
        send_channel_promo,
        IntervalTrigger(hours=4),
        args=(bot,),
        id="channel_promo_every_4h",
        replace_existing=True
    )
    logging.info("Scheduled channel promo every 4 hours")

def stop_scheduler():
    """Stop the scheduler"""
    if scheduler.running:
        scheduler.shutdown()
        logging.info("Scheduler stopped")
