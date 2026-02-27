# Database module for managing SQLite operations
import sqlite3
import aiosqlite
from datetime import datetime
from typing import List, Tuple, Optional, Dict, Set
from config import DATABASE_PATH

class Database:
    """Database management class for manicure booking bot"""
    
    def __init__(self):
        self.db_path = DATABASE_PATH
    
    async def init_db(self):
        """Initialize database tables"""
        async with aiosqlite.connect(self.db_path) as db:
            # create core tables if they don't exist
            await db.executescript("""
                -- Table for working days/hours configuration
                CREATE TABLE IF NOT EXISTS working_hours (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    is_available BOOLEAN DEFAULT 1,
                    is_closed BOOLEAN DEFAULT 0,
                    UNIQUE(date, time)
                );
                
                -- Table for client bookings
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    user_name TEXT NOT NULL,
                    contact TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    service TEXT DEFAULT '',
                    price TEXT DEFAULT ''
                );
                
                -- Table for scheduled reminders
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    booking_id INTEGER NOT NULL,
                    reminder_time TIMESTAMP NOT NULL,
                    sent BOOLEAN DEFAULT 0,
                    FOREIGN KEY(booking_id) REFERENCES bookings(id) ON DELETE CASCADE
                );
                
                -- Table for channel subscription check cache
                CREATE TABLE IF NOT EXISTS subscription_status (
                    user_id INTEGER PRIMARY KEY,
                    is_subscribed BOOLEAN DEFAULT 0,
                    checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Table for salon services managed by admin
                CREATE TABLE IF NOT EXISTS services (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    price TEXT NOT NULL,
                    photo TEXT DEFAULT ''
                );
            """)
            # apply simple migration: if old column name 'phone' exists rename to 'contact'
            cursor = await db.execute("PRAGMA table_info(bookings)")
            cols = [row[1] for row in await cursor.fetchall()]
            if 'contact' not in cols and 'phone' in cols:
                # SQLite supports renaming columns
                await db.execute("ALTER TABLE bookings RENAME COLUMN phone TO contact")
            
            # Add missing columns to bookings table if they don't exist
            if 'service' not in cols:
                try:
                    await db.execute("ALTER TABLE bookings ADD COLUMN service TEXT DEFAULT ''")
                except sqlite3.OperationalError:
                    pass  # Column might already exist
            
            if 'price' not in cols:
                try:
                    await db.execute("ALTER TABLE bookings ADD COLUMN price TEXT DEFAULT ''")
                except sqlite3.OperationalError:
                    pass  # Column might already exist
            
            await db.commit()
    
    async def add_working_hours(self, date: str, time: str):
        """Add a working hour slot"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT is_available, is_closed FROM working_hours WHERE date = ? AND time = ?",
                (date, time)
            )
            row = await cursor.fetchone()

            if row is None:
                await db.execute(
                    "INSERT INTO working_hours (date, time) VALUES (?, ?)",
                    (date, time)
                )
                await db.commit()
                return True

            is_available = int(row[0] or 0)
            is_closed = int(row[1] or 0)
            if is_closed == 1 or is_available == 0:
                # If slot has no active booking, allow admin to restore it.
                booking_cursor = await db.execute(
                    "SELECT 1 FROM bookings WHERE date = ? AND time = ? LIMIT 1",
                    (date, time)
                )
                has_booking = await booking_cursor.fetchone()
                if has_booking:
                    return False

                await db.execute(
                    "UPDATE working_hours SET is_closed = 0, is_available = 1 WHERE date = ? AND time = ?",
                    (date, time)
                )
                await db.commit()
                return True

            # Slot already exists and is open.
            return False
    
    async def get_available_dates(self) -> List[str]:
        """Get all dates with available slots"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT DISTINCT date FROM working_hours WHERE is_available = 1 AND is_closed = 0 ORDER BY date"
            )
            rows = await cursor.fetchall()
            return [row[0] for row in rows]
    
    async def get_available_times(self, date: str) -> List[str]:
        """Get available time slots for a specific date"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """SELECT time FROM working_hours 
                   WHERE date = ? AND is_available = 1 AND is_closed = 0
                   ORDER BY time""",
                (date,)
            )
            rows = await cursor.fetchall()
            return [row[0] for row in rows]

    async def get_dates_statuses(self, dates: List[str], low_slots_threshold: int = 2) -> Dict[str, str]:
        """Return status by date for calendar view.

        Status values:
        - "available": day has available slots
        - "few_slots": day has available slots but below/equal threshold
        - "closed": day exists in schedule and is marked closed
        - "off": no schedule for this day
        """
        if not dates:
            return {}

        placeholders = ",".join("?" for _ in dates)
        query = f"""
            SELECT
                date,
                SUM(CASE WHEN is_available = 1 AND is_closed = 0 THEN 1 ELSE 0 END) AS available_slots,
                MAX(is_closed) AS is_closed,
                COUNT(*) AS total_slots
            FROM working_hours
            WHERE date IN ({placeholders})
            GROUP BY date
        """
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(query, tuple(dates))
            rows = await cursor.fetchall()

        rows_map = {
            row[0]: {
                "available_slots": int(row[1] or 0),
                "is_closed": int(row[2] or 0),
                "total_slots": int(row[3] or 0),
            }
            for row in rows
        }

        statuses: Dict[str, str] = {}
        for date in dates:
            data = rows_map.get(date)
            if not data:
                statuses[date] = "off"
                continue
            if data["is_closed"] == 1:
                statuses[date] = "closed"
                continue
            if data["available_slots"] <= 0:
                statuses[date] = "off"
                continue
            if data["available_slots"] <= low_slots_threshold:
                statuses[date] = "few_slots"
                continue
            statuses[date] = "available"

        return statuses
    
    async def book_slot(self, user_id: int, user_name: str, contact: str, date: str, time: str, service: str = "", price: str = "") -> bool:
        """Book a time slot for a user"""
        async with aiosqlite.connect(self.db_path) as db:
            try:
                async with db.execute("BEGIN TRANSACTION"):
                    # Check if user already has a booking
                    cursor = await db.execute(
                        "SELECT COUNT(*) FROM bookings WHERE user_id = ?",
                        (user_id,)
                    )
                    result = await cursor.fetchone()
                    if result[0] > 0:
                        return False
                    
                    # Create booking
                    await db.execute(
                        """INSERT INTO bookings (user_id, user_name, contact, date, time, service, price)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (user_id, user_name, contact, date, time, service, price)
                    )
                    
                    # Mark slot as unavailable
                    await db.execute(
                        "UPDATE working_hours SET is_available = 0 WHERE date = ? AND time = ?",
                        (date, time)
                    )
                    
                    await db.commit()
                    return True
            except sqlite3.IntegrityError:
                return False
    
    async def cancel_booking(self, user_id: int) -> Optional[Tuple]:
        """Cancel user's booking and return booking details"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("BEGIN TRANSACTION"):
                # Get booking details
                cursor = await db.execute(
                    "SELECT id, user_name, contact, date, time FROM bookings WHERE user_id = ?",
                    (user_id,)
                )
                booking = await cursor.fetchone()
                
                if not booking:
                    return None
                
                booking_id, user_name, contact, date, time = booking
                
                # Delete booking
                await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
                
                # Delete associated reminders
                await db.execute("DELETE FROM reminders WHERE booking_id = ?", (booking_id,))
                
                # Mark slot as available
                await db.execute(
                    "UPDATE working_hours SET is_available = 1 WHERE date = ? AND time = ?",
                    (date, time)
                )
                
                await db.commit()
                return (booking_id, user_name, contact, date, time)
    
    async def cancel_booking_by_date_name(self, date: str, name: str) -> Optional[Tuple]:
        """Cancel booking by date and client name"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("BEGIN TRANSACTION"):
                # find booking
                cursor = await db.execute(
                    "SELECT id, user_id, contact, time FROM bookings WHERE date = ? AND user_name = ?",
                    (date, name)
                )
                booking = await cursor.fetchone()
                if not booking:
                    return None
                booking_id, user_id, contact, time = booking
                
                # Delete booking
                await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
                # Delete associated reminders
                await db.execute("DELETE FROM reminders WHERE booking_id = ?", (booking_id,))
                # Mark slot available
                await db.execute(
                    "UPDATE working_hours SET is_available = 1 WHERE date = ? AND time = ?",
                    (date, time)
                )
                await db.commit()
                return (booking_id, user_id, name, contact, date, time)
    
    async def cancel_booking_by_id(self, booking_id: int) -> Optional[Tuple]:
        """Cancel booking by ID"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("BEGIN TRANSACTION"):
                # find booking
                cursor = await db.execute(
                    "SELECT user_id, user_name, contact, date, time FROM bookings WHERE id = ?",
                    (booking_id,)
                )
                booking = await cursor.fetchone()
                if not booking:
                    return None
                user_id, user_name, contact, date, time = booking
                
                # Delete booking
                await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
                # Delete associated reminders
                await db.execute("DELETE FROM reminders WHERE booking_id = ?", (booking_id,))
                # Mark slot available
                await db.execute(
                    "UPDATE working_hours SET is_available = 1 WHERE date = ? AND time = ?",
                    (date, time)
                )
                await db.commit()
                return (booking_id, user_id, user_name, contact, date, time)
    
    async def get_user_booking(self, user_id: int) -> Optional[Tuple]:
        """Get user's current booking"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, date, time, user_name, contact FROM bookings WHERE user_id = ?",
                (user_id,)
            )
            return await cursor.fetchone()
    
    async def get_bookings_by_date(self, date: str) -> List[Tuple]:
        """Get all bookings for a specific date"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """SELECT id, user_id, user_name, contact, time FROM bookings 
                   WHERE date = ? ORDER BY time""",
                (date,)
            )
            return await cursor.fetchall()
    
    async def close_day(self, date: str):
        """Close a specific day (no bookings allowed)"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE working_hours SET is_closed = 1 WHERE date = ?",
                (date,)
            )
            await db.commit()
    
    async def open_day(self, date: str):
        """Open a closed day"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE working_hours SET is_closed = 0 WHERE date = ?",
                (date,)
            )
            await db.commit()
    
    async def add_reminder(self, user_id: int, booking_id: int, reminder_time: datetime):
        """Add a reminder task"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO reminders (user_id, booking_id, reminder_time)
                   VALUES (?, ?, ?)""",
                (user_id, booking_id, reminder_time)
            )
            await db.commit()

    async def remove_working_time(self, date: str, time: str):
        """Remove a specific working hour slot"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM working_hours WHERE date = ? AND time = ?",
                (date, time)
            )
            await db.commit()
    
    async def remove_working_day(self, date: str) -> Tuple[int, int]:
        """Remove an entire working day including slots and bookings.
        Returns tuple (#slots_removed, #bookings_removed)"""
        async with aiosqlite.connect(self.db_path) as db:
            # count slots
            cursor = await db.execute(
                "SELECT COUNT(*) FROM working_hours WHERE date = ?", (date,)
            )
            slots = (await cursor.fetchone())[0]
            
            # find bookings for date
            cursor = await db.execute(
                "SELECT id FROM bookings WHERE date = ?", (date,)
            )
            bookings = await cursor.fetchall()
            booking_ids = [row[0] for row in bookings]
            
            # remove reminders
            for bid in booking_ids:
                await db.execute("DELETE FROM reminders WHERE booking_id = ?", (bid,))
            # remove bookings
            await db.execute("DELETE FROM bookings WHERE date = ?", (date,))
            
            # remove working hours
            await db.execute("DELETE FROM working_hours WHERE date = ?", (date,))
            
            await db.commit()
            return slots, len(booking_ids)
    
    async def get_pending_reminders(self) -> List[Tuple]:
        """Get all pending reminders"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """SELECT r.id, r.user_id, b.date, b.time FROM reminders r
                   JOIN bookings b ON r.booking_id = b.id
                   WHERE r.sent = 0 AND r.reminder_time <= datetime('now')"""
            )
            return await cursor.fetchall()

    # ------------------------------------------------------------------
    # Service management methods
    # ------------------------------------------------------------------
    async def add_service(self, name: str, price: str, photo: str = "") -> bool:
        """Add a new service offered by the salon"""
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "INSERT INTO services (name, price, photo) VALUES (?, ?, ?)",
                    (name, price, photo)
                )
                await db.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    async def get_services(self) -> List[tuple]:
        """Return list of all services (id, name, price, photo)"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, name, price, photo FROM services ORDER BY id"
            )
            return await cursor.fetchall()

    async def get_service(self, service_id: int) -> Optional[tuple]:
        """Return a single service record by id"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, name, price, photo FROM services WHERE id = ?",
                (service_id,)
            )
            return await cursor.fetchone()

    async def delete_service(self, service_id: int) -> bool:
        """Delete a service by id"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM services WHERE id = ?", (service_id,))
            await db.commit()
            return True

    async def update_service(self, service_id: int, name: str, price: str, photo: str = "") -> bool:
        """Update service details"""
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "UPDATE services SET name = ?, price = ?, photo = ? WHERE id = ?",
                    (name, price, photo, service_id)
                )
                await db.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    async def get_subscription_summary(self) -> Tuple[int, int]:
        """Return (subscribed_count, total_count) from subscription_status table"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM subscription_status WHERE is_subscribed = 1"
            )
            subscribed = (await cursor.fetchone())[0]
            cursor = await db.execute("SELECT COUNT(*) FROM subscription_status")
            total = (await cursor.fetchone())[0]
            return subscribed, total
    
    async def mark_reminder_sent(self, reminder_id: int):
        """Mark reminder as sent"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE reminders SET sent = 1 WHERE id = ?",
                (reminder_id,)
            )
            await db.commit()
    
    async def get_active_bookings_for_reminders(self) -> List[Tuple]:
        """Get active bookings that need reminder setup on bot restart"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """SELECT id, user_id, date, time FROM bookings
                   WHERE datetime(date || ' ' || time) > datetime('now')
                   ORDER BY date, time"""
            )
            return await cursor.fetchall()

    async def get_user_ids_for_marketing(self) -> List[int]:
        """Return unique user IDs for periodic promo notifications."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT DISTINCT user_id FROM bookings
                UNION
                SELECT user_id FROM subscription_status
                """
            )
            rows = await cursor.fetchall()
            user_ids: Set[int] = set()
            for row in rows:
                try:
                    user_ids.add(int(row[0]))
                except (TypeError, ValueError):
                    continue
            return sorted(user_ids)

# Global database instance
db = Database()
