# Keyboard utilities for inline buttons
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime
from typing import List, TYPE_CHECKING, Dict

if TYPE_CHECKING:
    from aiogram.types import ReplyKeyboardMarkup

# Define main menu buttons with text - used in both inline and reply keyboards
MAIN_MENU_BUTTONS = [
    ("📅 Записаться на маникюр", "book_appointment"),
    ("💰 Прайсы", "show_prices"),
    ("🎨 Портфолио", "show_portfolio"),
    ("❌ Отменить запись", "cancel_booking")
]

ADMIN_MENU_BUTTONS = [
    ("💅 Управление услугами", "admin_manage_services"),
    ("➕ Добавить рабочие дни", "admin_add_days"),
    ("➖ Удалить рабочие дни", "admin_remove_days"),
    ("⏰ Добавить/удалить время", "admin_manage_times"),
    ("❌ Отменить запись клиента", "admin_cancel_booking"),
    ("🚫 Закрыть день", "admin_close_day"),
    ("📋 Просмотреть расписание", "admin_view_schedule"),
    ("👑 Админ-панель", "admin_menu"),
]

def get_main_menu() -> InlineKeyboardMarkup:
    """Get main menu inline keyboard"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text, callback_data=callback_data)]
        for text, callback_data in MAIN_MENU_BUTTONS
    ])
    return keyboard

def get_service_keyboard(services: list) -> InlineKeyboardMarkup:
    """Get keyboard with available services.

    `services` should be a list of tuples `(id, name, price, photo)` as returned
    by `db.get_services()`.
    """
    keyboard = []
    for svc in services:
        svc_id, service_name, price = svc[0], svc[1], svc[2]
        button_text = f"💅 {service_name} - {price}"
        keyboard.append([InlineKeyboardButton(text=button_text, callback_data=f"service_{svc_id}")])
    
    # Add back button
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_reply_menu() -> "ReplyKeyboardMarkup":
    """Get main reply keyboard for easier access"""
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    # the constructor requires a 'keyboard' list
    keyboard = ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text=text)]
        for text, _ in MAIN_MENU_BUTTONS
    ], resize_keyboard=True)
    return keyboard

def get_admin_reply_menu() -> "ReplyKeyboardMarkup":
    """Get admin reply keyboard for quick actions from chat input area."""
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=text)] for text, _ in ADMIN_MENU_BUTTONS],
        resize_keyboard=True
    )
    return keyboard

def get_dates_keyboard(dates: List[str], callback_prefix: str = "booking_date_") -> InlineKeyboardMarkup:
    """Get simple list keyboard with available dates"""
    keyboard = []
    
    # Display dates in rows of 3
    for i in range(0, len(dates), 3):
        row = []
        for date in dates[i:i+3]:
            row.append(InlineKeyboardButton(text=date, callback_data=f"{callback_prefix}{date}"))
        keyboard.append(row)
    
    # Add back button
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_smart_dates_keyboard(
    dates: List[str],
    statuses: Dict[str, str],
    callback_prefix: str = "booking_date_",
) -> InlineKeyboardMarkup:
    """Show only available booking dates.

    `statuses` values are expected: available/few_slots/closed/off.
    """
    keyboard = []
    available_dates = [d for d in dates if statuses.get(d) in {"available", "few_slots"}]

    for i in range(0, len(available_dates), 2):
        row = []
        for date in available_dates[i:i+2]:
            label = date
            if statuses.get(date) == "few_slots":
                label = f"{date} ⚠️"
            row.append(InlineKeyboardButton(text=label, callback_data=f"{callback_prefix}{date}"))
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_calendar_keyboard(
    dates: List[str],
    year: int = None,
    month: int = None,
    callback_prefix: str = "booking_date_",
) -> InlineKeyboardMarkup:
    """Generate an inline calendar view showing available dates"""
    import calendar, datetime

    # parse available dates into set per month
    parsed = []
    for d in dates:
        try:
            dt = datetime.datetime.strptime(d, "%d.%m.%Y")
            parsed.append(dt)
        except:
            continue
    
    if year is None or month is None:
        # choose first available date or today
        if parsed:
            first = parsed[0]
            year, month = first.year, first.month
        else:
            now = datetime.datetime.now()
            year, month = now.year, now.month
    
    av_days = {dt.day for dt in parsed if dt.year == year and dt.month == month}
    cal = calendar.monthcalendar(year, month)
    keyboard = []
    weekdays = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    # header row
    header = [InlineKeyboardButton(text=w, callback_data="ignore") for w in weekdays]
    keyboard.append(header)
    for week in cal:
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(text=" ", callback_data="ignore"))
            elif day in av_days:
                date_str = f"{day:02d}.{month:02d}.{year}"
                row.append(InlineKeyboardButton(text=str(day), callback_data=f"{callback_prefix}{date_str}"))
            else:
                row.append(InlineKeyboardButton(text=str(day), callback_data="ignore"))
        keyboard.append(row)
    # navigation
    prev_month = month - 1
    prev_year = year
    if prev_month < 1:
        prev_month = 12
        prev_year -= 1
    next_month = month + 1
    next_year = year
    if next_month > 12:
        next_month = 1
        next_year += 1
    keyboard.append([
        InlineKeyboardButton(text="⬅️", callback_data=f"prev_{prev_year}_{prev_month}"),
        InlineKeyboardButton(text="➡️", callback_data=f"next_{next_year}_{next_month}")
    ])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_times_keyboard(times: List[str]) -> InlineKeyboardMarkup:
    """Get keyboard with available time slots"""
    keyboard = []
    
    # Display times in rows of 3
    for i in range(0, len(times), 3):
        row = []
        for time in times[i:i+3]:
            row.append(InlineKeyboardButton(text=time, callback_data=f"time_{time}"))
        keyboard.append(row)
    
    # Add back button
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_confirmation_keyboard() -> InlineKeyboardMarkup:
    """Get confirmation keyboard (yes/no)"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_booking"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_menu")
        ]
    ])
    return keyboard

def get_channel_check_keyboard(channel_link: str) -> InlineKeyboardMarkup:
    """Get keyboard for channel subscription check"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подписаться", url=channel_link)],
        [InlineKeyboardButton(text="🔄 Проверить подписку", callback_data="check_subscription")]
    ])
    return keyboard

def get_portfolio_keyboard() -> InlineKeyboardMarkup:
    """Get portfolio keyboard with Instagram link"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Смотреть портфолио", url="https://www.instagram.com/mur_nails_tln/")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]
    ])
    return keyboard

def get_booking_action_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for booking action (keep/cancel)"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Оставить запись", callback_data="back_to_menu")],
        [InlineKeyboardButton(text="❌ Отменить запись", callback_data="confirm_cancel_booking")]
    ])
    return keyboard

# Admin keyboard functions
def get_admin_menu() -> InlineKeyboardMarkup:
    """Get admin panel menu keyboard"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text, callback_data=callback_data)]
        for text, callback_data in ADMIN_MENU_BUTTONS
        if callback_data != "admin_menu"
    ] + [
        [InlineKeyboardButton(text="⬅️ Выход", callback_data="back_to_menu")]
    ])
    return keyboard

def get_yes_no_keyboard(callback_yes: str, callback_no: str) -> InlineKeyboardMarkup:
    """Get yes/no confirmation keyboard"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да", callback_data=callback_yes),
            InlineKeyboardButton(text="❌ Нет", callback_data=callback_no)
        ]
    ])
    return keyboard
