# Handlers for user interactions
import logging
from datetime import datetime
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton


# helper pseudo-callback for reply-keyboard text handlers
class _PseudoCallback:
    def __init__(self, message: Message):
        self.message = message
        self.from_user = message.from_user
        self.bot = message.bot
        self.data = ""
    async def answer(self, *args, **kwargs):
        # answer by replying or doing nothing
        try:
            await self.message.answer(*args, **kwargs)
        except Exception as exc:
            logger.debug("Failed to answer pseudo callback: %s", exc)

class _PseudoEditableMessage:
    """Adapter that emulates edit_text for message handlers."""

    def __init__(self, message: Message):
        self._message = message

    async def edit_text(self, *args, **kwargs):
        return await self._message.answer(*args, **kwargs)

    async def answer(self, *args, **kwargs):
        return await self._message.answer(*args, **kwargs)

class _AdminPseudoCallback:
    """Pseudo callback used to run admin handlers from reply keyboard."""

    def __init__(self, message: Message, data: str):
        self.message = _PseudoEditableMessage(message)
        self.from_user = message.from_user
        self.bot = message.bot
        self.data = data

    async def answer(self, *args, **kwargs):
        text = args[0] if args else kwargs.get("text")
        if text and not kwargs.get("show_alert", False):
            await self.message.answer(text)

# helper to edit or send a new message depending on callback type
async def safe_edit(callback, *args, **kwargs):
    """Edit original message if possible, otherwise send a new message.
    Used to support both CallbackQuery and pseudo callbacks from reply-keyboard.
    """
    # pseudo callback doesn't support editing the user's message
    if isinstance(callback, _PseudoCallback):
        return await callback.message.answer(*args, **kwargs)
    else:
        try:
            return await callback.message.edit_text(*args, **kwargs)
        except Exception as e:
            from aiogram.exceptions import TelegramBadRequest
            if isinstance(e, TelegramBadRequest) and "message is not modified" in str(e):
                return None
            raise
from aiogram.fsm.context import FSMContext
from aiogram.filters import Command, StateFilter

from utils.states import BookingStates
from utils.keyboards import (
    get_main_menu,
    get_admin_menu,
    get_admin_reply_menu,
    ADMIN_MENU_BUTTONS,
    get_service_keyboard,
    get_smart_dates_keyboard,
    get_times_keyboard,
    get_confirmation_keyboard,
    get_channel_check_keyboard
)
from utils.helpers import (
    format_booking_message,
    format_admin_notification,
    format_cancel_notification,
    format_subscription_required_message,
    validate_contact,
    validate_name
)
from database.db import db
from config import ADMIN_ID, CHANNEL_ID, CHANNEL_LINK, SALON_ADDRESS, SALON_PHONE

router = Router()
logger = logging.getLogger(__name__)

# Command handlers
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Handle /start command"""
    await state.clear()
    
    # always show reply keyboard for convenience
    from utils.keyboards import get_reply_menu
    user_reply_kb = get_reply_menu()
    
    # Check if user is admin
    if message.from_user.id == ADMIN_ID:
        keyboard = get_admin_menu()
        await message.answer(
            "<b>👑 Добро пожаловать в админ-панель!</b>\n\n"
            "Выберите действие:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        await message.answer("Выберите действие ниже:", reply_markup=get_admin_reply_menu())
    else:
        # Check channel subscription
        try:
            member = await message.bot.get_chat_member(CHANNEL_ID, message.from_user.id)
            if member.status == "left" or member.status == "kicked":
                await message.answer(
                    format_subscription_required_message(),
                    reply_markup=get_channel_check_keyboard(CHANNEL_LINK),
                    parse_mode="HTML"
                )
                return
        except Exception as exc:
            logger.warning("Failed to check channel subscription in /start for user %s: %s", message.from_user.id, exc)
            # If channel check fails, show subscription required message
            await message.answer(
                format_subscription_required_message(),
                reply_markup=get_channel_check_keyboard(CHANNEL_LINK),
                parse_mode="HTML"
            )
            return
        
        # User is subscribed, show main menu with reply keyboard
        await message.answer(
            "<b>👋 Добро пожаловать!</b>\n\n"
            "Выберите действие:",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        await message.answer("Выберите действие ниже:", reply_markup=user_reply_kb)

@router.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext):
    """Go back to main menu"""
    await state.clear()
    
    text = ""  # text to set
    keyboard = None
    is_admin = callback.from_user.id == ADMIN_ID
    if is_admin:
        keyboard = get_admin_menu()
        text = (
            "<b>👑 Админ-панель</b>\n\n"
            "Выберите действие:")
    else:
        # show welcome text when returning from any submenu
        text = (
            "<b>👋 Добро пожаловать!</b>\n\n"
            "Выберите действие:")
        keyboard = get_main_menu()

    # determine if the existing message already contains the welcome text
    already_welcome = (
        not is_admin and callback.message.text and "Добро пожаловать" in callback.message.text
    )

    try:
        # always update the message text/keyboard to ensure correct buttons
        await callback.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    except Exception as e:
        # ignore 'message is not modified' errors
        from aiogram.exceptions import TelegramBadRequest
        if not isinstance(e, TelegramBadRequest) or "message is not modified" not in str(e):
            raise
    # only resend welcome message with reply keyboard if it wasn't already shown
    if not is_admin and not already_welcome:
        from utils.keyboards import get_reply_menu
        await callback.message.answer(
            text,
            reply_markup=get_reply_menu(),
            parse_mode="HTML"
        )
    if is_admin:
        await callback.message.answer("Выберите действие ниже:", reply_markup=get_admin_reply_menu())
    
    await callback.answer()

# Text button handlers (reply keyboard)
@router.message(F.text == "📅 Записаться на маникюр")
async def text_book(message: Message, state: FSMContext):
    pseudo = _PseudoCallback(message)
    pseudo.data = "book_appointment"
    await start_booking(pseudo, state)

@router.message(F.text == "💰 Прайсы")
async def text_prices(message: Message):
    pseudo = _PseudoCallback(message)
    pseudo.data = "show_prices"
    await show_prices(pseudo)

@router.message(F.text == "🎨 Портфолио")
async def text_portfolio(message: Message):
    pseudo = _PseudoCallback(message)
    pseudo.data = "show_portfolio"
    await show_portfolio(pseudo)

@router.message(F.text == "❌ Отменить запись")
async def text_cancel(message: Message):
    pseudo = _PseudoCallback(message)
    pseudo.data = "cancel_booking"
    await cancel_booking_request(pseudo)

@router.message(F.text.in_([text for text, _ in ADMIN_MENU_BUTTONS]))
async def text_admin_actions(message: Message, state: FSMContext):
    """Admin actions from reply keyboard in chat input area."""
    if message.from_user.id != ADMIN_ID:
        return

    callback_data = next((data for text, data in ADMIN_MENU_BUTTONS if text == message.text), None)
    if not callback_data:
        return

    from handlers import admin as admin_handlers

    handler_map = {
        "admin_menu": admin_handlers.admin_menu,
        "admin_manage_services": admin_handlers.admin_manage_services,
        "admin_add_days": admin_handlers.admin_add_days,
        "admin_remove_days": admin_handlers.admin_remove_days,
        "admin_manage_times": admin_handlers.admin_manage_times,
        "admin_cancel_booking": admin_handlers.admin_cancel_booking,
        "admin_close_day": admin_handlers.admin_close_day,
        "admin_view_schedule": admin_handlers.admin_view_schedule,
    }
    handler = handler_map.get(callback_data)
    if not handler:
        return

    pseudo = _AdminPseudoCallback(message, callback_data)
    await handler(pseudo, state)

# Prices and Portfolio handlers (no FSM)
@router.callback_query(F.data == "show_prices")
async def show_prices(callback: CallbackQuery):
    """Show prices"""
    from utils.keyboards import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]
    ])
    
    services = await db.get_services()
    if not services:
        await safe_edit(callback,
            "<b>💰 Наш прайс-лист</b>\n\n<i>Услуги пока не добавлены.</i>",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        await callback.answer()
        return

    # build a text message listing all services
    msg = "<b>💰 Наш прайс-лист</b>\n\n"
    for _id, name, price, photo in services:
        msg += f"💅 <b>{name}</b> — {price}\n"
    msg += "\n<i>Свяжитесь с нами для специальных предложений!</i>"

    await safe_edit(callback,
        msg,
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    # send individual photos if available
    for _id, name, price, photo in services:
        if photo:
            try:
                await callback.message.answer_photo(photo, caption=f"{name} — {price}")
            except Exception as exc:
                logger.warning("Failed to send service photo for '%s': %s", name, exc)

    await callback.answer()
@router.callback_query(F.data == "show_portfolio")
async def show_portfolio(callback: CallbackQuery):
    """Show portfolio"""
    from utils.keyboards import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Смотреть портфолио", url="https://www.instagram.com/mur_nails_tln/")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]
    ])
    
    await safe_edit(callback,
        "<b>🎨 Портфолио</b>\n\n"
        "Посмотрите примеры нашей работы в Instagram!",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

# Subscription check handler
@router.callback_query(F.data == "check_subscription")
async def check_subscription(callback: CallbackQuery):
    """Check if user is subscribed to channel"""
    try:
        member = await callback.bot.get_chat_member(CHANNEL_ID, callback.from_user.id)
        if member.status != "left" and member.status != "kicked":
            # User is subscribed
            await safe_edit(callback,
                "<b>✅ Спасибо за подписку!</b>\n\n"
                "Теперь вы можете записаться на маникюр.\n\n"
                "Выберите действие:",
                reply_markup=get_main_menu(),
                parse_mode="HTML"
            )
            await callback.answer("✅ Подписка подтверждена!")
            return
    except Exception as exc:
        logger.warning("Failed to check subscription for user %s: %s", callback.from_user.id, exc)
    
    # Not subscribed
    await safe_edit(callback,
        format_subscription_required_message(),
        reply_markup=get_channel_check_keyboard(CHANNEL_LINK),
        parse_mode="HTML"
    )
    await callback.answer("❌ Вы не подписаны на канал")

# Booking process handlers
@router.callback_query(F.data == "book_appointment")
async def start_booking(callback: CallbackQuery, state: FSMContext):
    """Start booking process"""
    # Check subscription first
    try:
        member = await callback.bot.get_chat_member(CHANNEL_ID, callback.from_user.id)
        if member.status == "left" or member.status == "kicked":
            await callback.answer("❌ Необходимо подписаться на канал", show_alert=True)
            return
    except Exception as exc:
        logger.warning("Subscription check failed before booking for user %s: %s", callback.from_user.id, exc)
        await callback.answer("❌ Ошибка при проверке подписки", show_alert=True)
        return
    
    # Check if user already has a booking
    existing_booking = await db.get_user_booking(callback.from_user.id)
    if existing_booking:
        await callback.answer("⚠️ У вас уже есть активная запись", show_alert=True)
        return
    
    await state.set_state(BookingStates.waiting_for_service)
    
    # load current services list from database
    services = await db.get_services()
    if not services:
        await safe_edit(callback,
            "❌ В данный момент услуги не добавлены. Пожалуйста, попробуйте позже.",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        await callback.answer()
        return

    await safe_edit(callback,
        "<b>💅 Выберите услугу</b>",
        reply_markup=get_service_keyboard(services),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(BookingStates.waiting_for_service, F.data.startswith("service_"))
async def select_service(callback: CallbackQuery, state: FSMContext):
    """Select service for booking"""
    # parse service id
    service_id = callback.data.replace("service_", "")
    try:
        service_id = int(service_id)
    except ValueError:
        await callback.answer("❌ Неверный выбор услуги", show_alert=True)
        return
    svc = await db.get_service(service_id)
    if not svc:
        await callback.answer("❌ Услуга не найдена", show_alert=True)
        return
    _, service_name, price, _ = svc
    await state.update_data(booking_service=service_name, booking_price=price)
    
    await state.set_state(BookingStates.waiting_for_date)
    dates = await db.get_available_dates()
    statuses = await db.get_dates_statuses(dates)
    await state.update_data(av_dates=dates)
    
    available_dates = [d for d in dates if statuses.get(d) in {"available", "few_slots"}]
    if not available_dates:
        await safe_edit(callback,
            "❌ К сожалению, нет доступных дат для записи.\n\n"
            "Попробуйте позже или свяжитесь с администратором.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]
            ]),
            parse_mode="HTML"
        )
    else:
        few_days = [d for d in dates if statuses.get(d) == "few_slots"][:5]

        legend_lines = []
        if few_days:
            legend_lines.append("⚠️ <b>Мало мест:</b> " + ", ".join(few_days))
        legend_text = "\n".join(legend_lines)
        if legend_text:
            legend_text = f"\n\n{legend_text}"

        await safe_edit(callback,
            "<b>📅 Выберите дату</b>\n"
            "<i>Показываются только дни с доступными слотами.</i>"
            f"{legend_text}",
            reply_markup=get_smart_dates_keyboard(dates, statuses),
            parse_mode="HTML"
        )
    
    await callback.answer()



@router.callback_query(BookingStates.waiting_for_date, F.data.startswith("booking_date_"))
async def select_date(callback: CallbackQuery, state: FSMContext):
    """Select date for booking"""
    date = callback.data.replace("booking_date_", "")
    await state.update_data(booking_date=date)
    
    times = await db.get_available_times(date)
    
    if not times:
        await callback.answer("❌ Нет доступного времени на эту дату", show_alert=True)
        return
    
    await state.set_state(BookingStates.waiting_for_time)
    await safe_edit(callback,
        f"<b>⏰ Выберите время на {date}</b>\n\n"
        "Доступное время:",
        reply_markup=get_times_keyboard(times),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(BookingStates.waiting_for_time, F.data.startswith("time_"))
async def select_time(callback: CallbackQuery, state: FSMContext):
    """Select time for booking"""
    time = callback.data.replace("time_", "")
    await state.update_data(booking_time=time)
    
    await state.set_state(BookingStates.waiting_for_name)
    await safe_edit(callback,
        "<b>👤 Введите ваше имя</b>\n\n"
        "Пожалуйста, напишите ваше полное имя:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]]),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(BookingStates.waiting_for_name)
async def input_name(message: Message, state: FSMContext):
    """Input user name"""
    name = message.text.strip()
    
    if not validate_name(name):
        await message.answer(
            "❌ Имя должно содержать минимум 2 символа и не содержать цифры.\n\n"
            "Попробуйте ещё раз:"
        )
        return
    
    await state.update_data(user_name=name)
    await state.set_state(BookingStates.waiting_for_contact)
    
    await message.answer(
        "<b>📱 Укажите ваш Instagram для связи</b>\n\n"
        "Например: @crystal_with_luv",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]]
        ),
        parse_mode="HTML"
    )

@router.message(BookingStates.waiting_for_contact)
async def input_contact(message: Message, state: FSMContext):
    """Input user contact (Instagram)"""
    contact = message.text.strip()
    
    if not validate_contact(contact):
        await message.answer(
            "❌ Некорректный контакт. Укажите ваш Instagram (@username) или другой канал связи.\n\n"
            "Пример: @crystal_with_luv"
        )
        return
    
    await state.update_data(contact=contact)
    await state.set_state(BookingStates.waiting_for_confirmation)
    
    data = await state.get_data()
    confirmation_message = format_booking_message(
        data['user_name'],
        contact,
        data['booking_date'],
        data['booking_time'],
        data.get('booking_service', ''),
        data.get('booking_price', ''),
        SALON_ADDRESS,
        SALON_PHONE
    )
    
    await message.answer(
        f"{confirmation_message}\n\n"
        "<b>Всё верно?</b>",
        reply_markup=get_confirmation_keyboard(),
        parse_mode="HTML"
    )

@router.callback_query(BookingStates.waiting_for_confirmation, F.data == "confirm_booking")
async def confirm_booking(callback: CallbackQuery, state: FSMContext):
    """Confirm booking"""
    # acknowledge the button press immediately to avoid apparent lag
    await callback.answer("⏳ Обработка...", show_alert=False)
    # prevent double-click: remove inline keyboard right away
    await callback.message.edit_reply_markup()

    data = await state.get_data()
    
    # Save booking to database
    success = await db.book_slot(
        callback.from_user.id,
        data['user_name'],
        data['contact'],
        data['booking_date'],
        data['booking_time'],
        data.get('booking_service', ''),
        data.get('booking_price', '')
    )
    
    if not success:
        # re-show menu or inform user
        await safe_edit(callback,
            "❌ Ошибка при сохранении записи. Возможно, у вас уже есть активная запись.",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        return
    
    # Get booking ID for reminder setup
    booking = await db.get_user_booking(callback.from_user.id)
    booking_id = booking[0]
    
    # Schedule reminder if needed
    from handlers.scheduler import schedule_reminder
    await schedule_reminder(callback.bot, callback.from_user.id, data['booking_date'], data['booking_time'])
    
    # Notify admin
    admin_message = format_admin_notification(
        data['user_name'],
        data['contact'],
        data['booking_date'],
        data['booking_time']
    )
    
    try:
        await callback.bot.send_message(ADMIN_ID, admin_message, parse_mode="HTML")
    except Exception as exc:
        logger.warning("Failed to send admin booking notification: %s", exc)
    
    # Notify admin with full schedule for the date (no channel posting)
    from utils.helpers import format_schedule_message
    bookings = await db.get_bookings_by_date(data['booking_date'])
    schedule_msg = format_schedule_message(data['booking_date'], bookings)
    # send schedule only to admin
    try:
        await callback.bot.send_message(ADMIN_ID, schedule_msg, parse_mode="HTML")
    except Exception as exc:
        logger.warning("Failed to send schedule message to admin: %s", exc)
    
    await state.clear()
    await safe_edit(callback,
        "<b>✅ Спасибо!</b>\n\n"
        f"Ваша запись успешно создана на <b>{data['booking_date']}</b> в <b>{data['booking_time']}</b>\n"
        f"🔹 <b>Стоимость:</b> {data.get('booking_price', '—')}\n"
        f"🔹 <b>Куда ехать:</b> {SALON_ADDRESS}\n"
        f"🔹 <b>Номер для связи:</b> {SALON_PHONE}\n\n"
        "Мы пришлём вам напоминание за 24 часа до визита.\n\n"
        "Выберите действие:",
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )

# Cancel booking handlers
@router.callback_query(F.data == "cancel_booking")
async def cancel_booking_request(callback: CallbackQuery):
    """Request to cancel booking"""
    booking = await db.get_user_booking(callback.from_user.id)
    
    if not booking:
        await callback.answer("❌ У вас нет активных записей", show_alert=True)
        return
    
    booking_id, date, time, name, contact = booking
    
    from utils.keyboards import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Отменить запись", callback_data="confirm_cancel_booking")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_menu")]
    ])
    
    await safe_edit(callback,
        f"<b>❌ Отмена записи</b>\n\n"
        f"<b>Дата:</b> {date}\n"
        f"<b>Время:</b> {time}\n\n"
        f"<b>Вы уверены, что хотите отменить запись?</b>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "confirm_cancel_booking")
async def confirm_cancel_booking(callback: CallbackQuery):
    """Confirm cancel booking"""
    result = await db.cancel_booking(callback.from_user.id)
    
    if not result:
        await callback.answer("❌ Ошибка при отмене записи", show_alert=True)
        return
    
    booking_id, user_name, contact, date, time = result
    
    # Remove scheduled reminder
    from handlers.scheduler import cancel_reminder
    await cancel_reminder(callback.from_user.id)
    
    # Send notification to admin about cancellation
    cancel_notification = format_cancel_notification(user_name, contact, date, time)
    try:
        await callback.bot.send_message(ADMIN_ID, cancel_notification, parse_mode="HTML")
    except Exception as e:
        logging.error(f"Error sending cancellation notification to admin {ADMIN_ID}: {e}")
    
    await callback.message.edit_text(
        "<b>✅ Запись отменена</b>\n\n"
        "Выберите действие:",
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )
    await callback.answer("Запись успешно отменена")


@router.callback_query(F.from_user.id != ADMIN_ID)
async def fallback_callback(callback: CallbackQuery):
    """Catch-all callback handler for easier debugging of unmatched callbacks."""
    logger.info("Unhandled callback received: data=%r user_id=%s", callback.data, callback.from_user.id)
    await callback.answer()


@router.message(StateFilter(None), F.from_user.id != ADMIN_ID)
async def fallback_message(message: Message):
    """Catch-all message handler to prevent dropped updates."""
    text = (message.text or "").strip()
    logger.info("Unhandled message received: text=%r user_id=%s", text, message.from_user.id)

