# Helper utilities
from datetime import datetime, timedelta
from typing import List
import re

def get_next_month_dates() -> List[str]:
    """Generate list of dates for the next month"""
    today = datetime.now()
    dates = []
    
    for i in range(31):  # Generate dates for next month
        date = today + timedelta(days=i)
        dates.append(date.strftime("%d.%m.%Y"))
    
    return dates

def format_booking_message(name: str, contact: str, date: str, time: str, service: str = "", price: str = "", address: str = "", phone: str = "") -> str:
    """Format booking confirmation message"""
    html_message = f"Здравствуйте! 🌸\n"
    html_message += "Пожалуйста, подтвердите данные.\n\n"
    html_message += f"<b>Имя:</b> {name}\n"
    html_message += f"<b>Instagram:</b> {contact}\n"
    html_message += f"<b>Дата и время:</b> {date} {time}\n"
    
    if price:
        html_message += f"<b>Стоимость:</b> {price}\n"
    
    html_message += f"\n<i>Если планы изменились — пожалуйста, предупредите заранее. Жду вас! 💅✨</i>"
    
    return html_message

def format_admin_notification(name: str, contact: str, date: str, time: str) -> str:
    """Format notification for admin about new booking"""
    html_message = f"""
    <b>📋 Новая запись на маникюр</b>
    
    👤 <b>Клиент:</b> {name}
    📸 <b>Instagram:</b> {contact}
    📅 <b>Дата:</b> {date}
    ⏰ <b>Время:</b> {time}
    
    <b>Дата/время создания:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')}
    """
    return html_message

def format_cancel_notification(name: str, contact: str, date: str, time: str) -> str:
    """Format notification for admin about cancelled booking"""
    html_message = f"""
    <b>❌ Отменена запись на маникюр</b>
    
    👤 <b>Клиент:</b> {name}
    📸 <b>Instagram:</b> {contact}
    📅 <b>Дата:</b> {date}
    ⏰ <b>Время:</b> {time}
    
    <b>Дата/время отмены:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')}
    """
    return html_message

def format_schedule_message(date: str, bookings: List[tuple]) -> str:
    """Format schedule message for channel"""
    html_message = f"<b>📅 Расписание на {date}</b>\n\n"
    
    if not bookings:
        html_message += "<i>Нет записей на этот день</i>"
    else:
        html_message += "<b>Записи:</b>\n"
        for i, booking in enumerate(bookings, 1):
            time, name = booking[4], booking[2]
            html_message += f"{i}. <b>{time}</b> - {name}\n"
    
    return html_message

def format_prices_message(services: list | None = None) -> str:
    """Format prices message.

    If `services` is provided (list of tuples id,name,price,photo) it will use
    that data. Otherwise a placeholder hard-coded message is returned for
    backward compatibility.
    """
    html_message = "<b>💰 Наш прайс-лист</b>\n\n"
    if services:
        for _id, name, price, photo in services:
            html_message += f"💅 <b>{name}</b> — {price}\n"
    else:
        # fallback sample data
        html_message += (
            "💅 <b>Френч</b> — 1000₽\n"
            "💎 <b>Квадрат</b> — 500₽\n"
        )
    html_message += "\n<i>Свяжитесь с нами для специальных предложений!</i>"
    return html_message

def format_subscription_required_message() -> str:
    """Format subscription required message"""
    html_message = """
    <b>⚠️ Подписка обязательна</b>
    
    Для записи на маникюр необходимо подписаться на наш канал.
    
    Это поможет вам узнавать о новых услугах и специальных предложениях!
    """
    return html_message

def validate_contact(contact: str) -> bool:
    """Validate instagram handle or contact string"""
    # simple rule: must start with @ and be longer than 1 char, or just be at least 2 chars
    if contact.startswith("@") and len(contact) > 1:
        return True
    return len(contact.strip()) >= 2

def validate_name(name: str) -> bool:
    """Validate name (at least 2 characters, no numbers)"""
    if len(name) < 2:
        return False
    return not any(char.isdigit() for char in name)
