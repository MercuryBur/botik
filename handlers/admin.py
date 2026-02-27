# Admin handlers for management functions
import logging
import re
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

from utils.states import AdminStates
from utils.keyboards import get_admin_menu, get_admin_reply_menu
from utils.helpers import format_cancel_notification
from database.db import db
from config import ADMIN_ID, WORKING_HOURS

router = Router()

def is_admin(user_id: int) -> bool:
    """Check if user is admin"""
    return user_id == ADMIN_ID

# Admin menu handler
@router.callback_query(F.data == "admin_menu")
async def admin_menu(callback: CallbackQuery, state: FSMContext):
    """Show admin menu"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    
    await state.clear()
    await callback.message.edit_text(
        "<b>👑 Админ-панель</b>\n\n"
        "Что вы хотите сделать?",
        reply_markup=get_admin_menu(),
        parse_mode="HTML"
    )
    # Keep admin reply keyboard visible in chat input area.
    await callback.message.answer("Выберите действие ниже:", reply_markup=get_admin_reply_menu())
    await callback.answer()

# ------------------------------------------------------------------
# Service management callbacks
# ------------------------------------------------------------------
@router.callback_query(F.data == "admin_manage_services")
async def admin_manage_services(callback: CallbackQuery, state: FSMContext):
    """Show service management menu"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    await state.set_state(AdminStates.managing_services)

    services = await db.get_services()
    # start with an empty keyboard list to avoid validation errors
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    # add the option to create a new service
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="➕ Добавить услугу", callback_data="admin_add_service")
    ])
    if services:
        for _id, name, price, photo in services:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text=f"❌ {name} - {price}", callback_data=f"delete_service_{_id}")
            ])
    # back to admin menu
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")
    ])

    await callback.message.edit_text(
        "<b>💅 Управление услугами</b>\n\n"
        "Добавляйте, просматривайте или удаляйте услуги.\n\nЧто вы хотите сделать?",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "admin_add_service")
async def admin_add_service(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    await state.set_state(AdminStates.adding_service_name)
    await callback.message.edit_text(
        "<b>➕ Добавление услуги</b>\n\n"
        "Введите название услуги:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_menu")]
        ]),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.adding_service_name)
async def process_service_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    name = message.text.strip()
    if not name:
        await message.answer("❌ Название не может быть пустым. Попробуйте ещё раз.")
        return
    await state.update_data(new_service_name=name)
    await state.set_state(AdminStates.adding_service_price)
    await message.answer(
        "Введите цену услуги (например, 1000₽):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
        ]),
        parse_mode="HTML"
    )

@router.message(AdminStates.adding_service_price)
async def process_service_price(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    price = message.text.strip()
    if not price:
        await message.answer("❌ Цена не может быть пустой. Укажите стоимость услуги.")
        return
    await state.update_data(new_service_price=price)
    await state.set_state(AdminStates.adding_service_photo)
    await message.answer(
        "Пришлите фото услуги или отправьте /skip для пропуска.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
        ]),
        parse_mode="HTML"
    )

@router.message(AdminStates.adding_service_photo)
async def process_service_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    name = data.get("new_service_name")
    price = data.get("new_service_price")
    # determine if user sent photo or /skip
    if message.content_type == "photo":
        photo_id = message.photo[-1].file_id
        success = await db.add_service(name, price, photo_id)
    elif message.text and message.text.strip().lower() == "/skip":
        success = await db.add_service(name, price, "")
    else:
        await message.answer("Отправьте фотографию или введите /skip, чтобы пропустить.")
        return

    await state.clear()
    if success:
        await message.answer(
            "✅ Услуга добавлена!\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
    else:
        await message.answer(
            "⚠️ Не удалось добавить услугу (возможно, уже существует).\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )

# deletion handler
@router.callback_query(F.data.startswith("delete_service_"))
async def admin_delete_service(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    svc_id = callback.data.split("_")[-1]
    try:
        svc_id = int(svc_id)
    except ValueError:
        await callback.answer("❌ Неверный идентификатор услуги", show_alert=True)
        return
    await db.delete_service(svc_id)
    await callback.answer("✅ Услуга удалена", show_alert=True)
    # refresh service menu
    await admin_manage_services(callback, state)

# Add working days
@router.callback_query(F.data == "admin_add_days")
async def admin_add_days(callback: CallbackQuery, state: FSMContext):
    """Start manual adding working days."""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    
    await state.set_state(AdminStates.adding_days)

    await callback.message.edit_text(
        "<b>➕ Добавить рабочие дни</b>\n\n"
        "Введите даты через пробел в формате <code>ДД.ММ.ГГГГ</code>.\n\n"
        "Пример:\n"
        "<code>01.03.2026 02.03.2026 05.03.2026</code>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
        ]),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.adding_days)
async def process_add_days_input_dates(message: Message, state: FSMContext):
    """Parse manual dates and ask for working times."""
    if not is_admin(message.from_user.id):
        return

    raw_dates = (message.text or "").strip().replace(",", " ")
    parts = [p for p in raw_dates.split() if p]
    if not parts:
        await message.answer("❌ Введите хотя бы одну дату в формате ДД.ММ.ГГГГ.")
        return

    valid_dates = []
    invalid_dates = []
    date_pattern = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
    for part in parts:
        if date_pattern.match(part):
            valid_dates.append(part)
        else:
            invalid_dates.append(part)

    if not valid_dates:
        await message.answer(
            "❌ Не удалось распознать даты.\n"
            "Пример: <code>01.03.2026 02.03.2026</code>",
            parse_mode="HTML"
        )
        return

    await state.update_data(new_working_dates=sorted(set(valid_dates)))
    await state.set_state(AdminStates.adding_days_times)

    invalid_part = ""
    if invalid_dates:
        invalid_part = f"\n⚠️ Пропущены некорректные значения: {', '.join(invalid_dates)}\n"

    await message.answer(
        "<b>⏰ Выберите рабочее время</b>\n\n"
        "Теперь введите время через пробел в формате <code>ЧЧ:ММ</code>.\n"
        f"Рекомендованные слоты:\n<code>{' '.join(WORKING_HOURS)}</code>"
        f"{invalid_part}\n"
        "Пример:\n<code>10:00 12:00 15:00</code>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
        ])
    )

@router.message(AdminStates.adding_days_times)
async def process_add_days_input_times(message: Message, state: FSMContext):
    """Parse manual times and create slots for all entered dates."""
    if not is_admin(message.from_user.id):
        return

    raw_times = (message.text or "").strip().replace(",", " ")
    parts = [p for p in raw_times.split() if p]
    if not parts:
        await message.answer("❌ Введите хотя бы одно время в формате ЧЧ:ММ.")
        return

    valid_times = []
    invalid_times = []
    time_pattern = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    for part in parts:
        if time_pattern.match(part):
            valid_times.append(part)
        else:
            invalid_times.append(part)

    if not valid_times:
        await message.answer(
            "❌ Не удалось распознать время.\n"
            "Пример: <code>10:00 12:30 15:00</code>",
            parse_mode="HTML"
        )
        return

    data = await state.get_data()
    dates = data.get("new_working_dates", [])
    times = sorted(set(valid_times))

    added = 0
    skipped = 0
    for date in dates:
        for time in times:
            success = await db.add_working_hours(date, time)
            if success:
                added += 1
            else:
                skipped += 1

    invalid_part = ""
    if invalid_times:
        invalid_part = f"\n⚠️ Пропущены некорректные значения времени: {', '.join(invalid_times)}"

    await state.clear()
    await message.answer(
        "✅ <b>Рабочие дни обновлены</b>\n\n"
        f"Дат: <b>{len(dates)}</b>\n"
        f"Временных слотов на дату: <b>{len(times)}</b>\n"
        f"Добавлено новых слотов: <b>{added}</b>\n"
        f"Пропущено (уже существовали): <b>{skipped}</b>"
        f"{invalid_part}\n\n"
        "Что вы хотите сделать дальше?",
        parse_mode="HTML",
        reply_markup=get_admin_menu()
    )

# Remove working days
@router.callback_query(F.data == "admin_remove_days")
async def admin_remove_days(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    await state.set_state(AdminStates.removing_days)
    
    # Get available dates
    dates = await db.get_available_dates()
    if not dates:
        await callback.message.edit_text(
            "❌ Нет доступных дат для удаления.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return
    
    keyboard = []
    for date in dates:
        keyboard.append([InlineKeyboardButton(text=date, callback_data=f"admin_rmday_{date}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])
    
    await callback.message.edit_text(
        "<b>➖ Удалить рабочие дни</b>\n\n"
        "Выберите дату для удаления:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.removing_days, F.data.startswith("admin_rmday_"))
async def process_remove_days(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    
    date = callback.data.replace("admin_rmday_", "")
    slots, bookings = await db.remove_working_day(date)
    
    await callback.answer(f"✅ Удалено {slots} слотов и {bookings} записей на {date}")
    await callback.message.edit_text(
        f"✅ <b>Удалено {slots} слотов и {bookings} записей на {date}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
        ]),
        parse_mode="HTML"
    )
    await state.clear()

# Manage times
@router.callback_query(F.data == "admin_manage_times")
async def admin_manage_times(callback: CallbackQuery, state: FSMContext):
    """Manage times for working days"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить время", callback_data="admin_add_time")],
        [InlineKeyboardButton(text="➖ Удалить время", callback_data="admin_remove_time")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
    ])
    
    await callback.message.edit_text(
        "<b>⏰ Управление временными слотами</b>\n\n"
        "Выберите действие:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

# add time workflow
@router.callback_query(F.data == "admin_add_time")
async def admin_add_time(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    # ask for date to add time to
    await state.set_state(AdminStates.adding_time)
    dates = await db.get_available_dates()
    if not dates:
        await callback.message.edit_text(
            "❌ Нет доступных дат. Сначала добавьте рабочие дни.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
            ]),
            parse_mode="HTML"
        )
        await state.clear()
        return
    keyboard = []
    for date in dates:
        keyboard.append([InlineKeyboardButton(text=date, callback_data=f"admin_addtime_date_{date}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])
    await callback.message.edit_text(
        "<b>➕ Добавить время</b>\n\n"
        "Выберите дату, к которой нужно добавить слот:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.adding_time, F.data.startswith("admin_addtime_date_"))
async def admin_add_time_select_date(callback: CallbackQuery, state: FSMContext):
    date = callback.data.replace("admin_addtime_date_", "")
    await state.update_data(chosen_date=date)
    # show all WORKING_HOURS with buttons
    keyboard = []
    for t in WORKING_HOURS:
        keyboard.append([InlineKeyboardButton(text=t, callback_data=f"addtime_{t}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_add_time")])
    await callback.message.edit_text(
        f"<b>Выберите время для даты {date}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.adding_time, F.data.startswith("addtime_"))
async def admin_add_time_confirm(callback: CallbackQuery, state: FSMContext):
    time = callback.data.replace("addtime_", "")
    data = await state.get_data()
    date = data.get("chosen_date")
    if date:
        success = await db.add_working_hours(date, time)
        if success:
            await callback.message.edit_text(
                f"✅ Слот {time} добавлен на {date}.\n\nЧто вы хотите сделать?",
                reply_markup=get_admin_menu(),
                parse_mode="HTML"
            )
        else:
            await callback.message.edit_text(
                f"⚠️ Слот {time} уже существует на {date}.\n\nЧто вы хотите сделать?",
                reply_markup=get_admin_menu(),
                parse_mode="HTML"
            )
    await state.clear()
    await callback.answer()

# remove time workflow
@router.callback_query(F.data == "admin_remove_time")
async def admin_remove_time(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    await state.set_state(AdminStates.removing_time)
    dates = await db.get_available_dates()
    if not dates:
        await callback.message.edit_text(
            "❌ Нет доступных дат для удаления времени.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return
    keyboard = []
    for date in dates:
        keyboard.append([InlineKeyboardButton(text=date, callback_data=f"admin_rmtime_date_{date}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])

    await callback.message.edit_text(
        "<b>➖ Удалить время</b>\n\n"
        "Выберите дату:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.removing_time, F.data.startswith("admin_rmtime_date_"))
async def admin_remove_time_select_date(callback: CallbackQuery, state: FSMContext):
    date = callback.data.replace("admin_rmtime_date_", "")
    await state.update_data(chosen_date=date)
    times = await db.get_available_times(date)
    if not times:
        await callback.message.edit_text(
            f"❌ Нет слотов для удаления на {date}.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return
    keyboard = []
    for t in times:
        keyboard.append([InlineKeyboardButton(text=t, callback_data=f"rmtime_{t}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])
    await callback.message.edit_text(
        f"<b>Выберите время для удаления на {date}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.removing_time, F.data.startswith("rmtime_"))
async def admin_remove_time_confirm(callback: CallbackQuery, state: FSMContext):
    time = callback.data.replace("rmtime_", "")
    data = await state.get_data()
    date = data.get("chosen_date")
    if date:
        # remove the time slot
        await db.remove_working_time(date, time)
        await callback.message.edit_text(
            f"✅ Слот {time} удалён с {date}.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
    await state.clear()
    await callback.answer()

# Cancel booking
@router.callback_query(F.data == "admin_cancel_booking")
async def admin_cancel_booking(callback: CallbackQuery, state: FSMContext):
    """Cancel user's booking (admin function) - select date first"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    
    await state.set_state(AdminStates.canceling_booking)
    dates = await db.get_available_dates()
    
    if not dates:
        await callback.message.edit_text(
            "❌ Нет доступных дат с записями.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return
    
    keyboard = []
    for date in dates:
        keyboard.append([InlineKeyboardButton(text=date, callback_data=f"admin_cancel_date_{date}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])
    
    await callback.message.edit_text(
        "<b>❌ Отмена записи клиента</b>\n\n"
        "Выберите дату:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.canceling_booking, F.data.startswith("admin_cancel_date_"))
async def admin_cancel_booking_select_date(callback: CallbackQuery, state: FSMContext):
    """Select date, then show bookings for that date"""
    if not is_admin(callback.from_user.id):
        return
    
    date = callback.data.replace("admin_cancel_date_", "")
    await state.update_data(cancel_date=date)
    
    bookings = await db.get_bookings_by_date(date)
    if not bookings:
        await callback.message.edit_text(
            f"❌ Нет записей на {date}.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return
    
    keyboard = []
    for booking in bookings:
        booking_id, user_id, name, contact, time = booking
        display_text = f"{name} - {time}"
        keyboard.append([InlineKeyboardButton(text=display_text, callback_data=f"canc_book_{booking_id}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_cancel_booking")])
    
    await callback.message.edit_text(
        f"<b>Записи на {date}</b>\n\nВыберите клиента:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.canceling_booking, F.data.startswith("canc_book_"))
async def process_cancel_booking(callback: CallbackQuery, state: FSMContext):
    """Process canceling selected booking"""
    if not is_admin(callback.from_user.id):
        return
    
    booking_id = int(callback.data.replace("canc_book_", ""))
    result = await db.cancel_booking_by_id(booking_id)
    
    if result:
        booking_id, user_id, client_name, contact, date_ret, time = result
        from handlers.scheduler import cancel_reminder
        await cancel_reminder(user_id)

        # Notify client that admin cancelled their booking
        try:
            await callback.bot.send_message(
                user_id,
                (
                    "❌ <b>Ваша запись была отменена администратором</b>\n\n"
                    f"Дата: <b>{date_ret}</b>\n"
                    f"Время: <b>{time}</b>\n\n"
                    "Пожалуйста, свяжитесь с нами или перезапишитесь на другую дату."
                ),
                parse_mode="HTML"
            )
        except Exception as e:
            logging.error(f"Error sending cancellation message to user {user_id}: {e}")
        
        # Send notification about cancellation
        cancel_notification = format_cancel_notification(client_name, contact, date_ret, time)
        try:
            await callback.bot.send_message(ADMIN_ID, cancel_notification, parse_mode="HTML")
        except Exception as e:
            logging.error(f"Error sending cancellation notification to admin {ADMIN_ID}: {e}")
        
        await callback.message.edit_text(
            f"✅ Запись клиента {client_name} на {date_ret} в {time} отменена\n\n"
            "Выберите действие:",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
    else:
        await callback.message.edit_text(
            "❌ Ошибка при отмене записи.",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
    
    await state.clear()
    await callback.answer()

# Close day
@router.callback_query(F.data == "admin_close_day")
async def admin_close_day(callback: CallbackQuery, state: FSMContext):
    """Close a specific day - button selection"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    
    await state.set_state(AdminStates.closing_day)
    dates = await db.get_available_dates()
    
    if not dates:
        await callback.message.edit_text(
            "❌ Нет доступных дат для закрытия.\n\nЧто вы хотите сделать?",
            reply_markup=get_admin_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return
    
    keyboard = []
    for date in dates:
        keyboard.append([InlineKeyboardButton(text=date, callback_data=f"admin_closeday_{date}")])
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])
    
    await callback.message.edit_text(
        "<b>🚫 Закрыть день</b>\n\n"
        "Выберите дату для закрытия:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(AdminStates.closing_day, F.data.startswith("admin_closeday_"))
async def process_close_day(callback: CallbackQuery, state: FSMContext):
    """Process closing day - button version"""
    if not is_admin(callback.from_user.id):
        return
    
    date = callback.data.replace("admin_closeday_", "")
    await db.close_day(date)
    
    await callback.answer(f"✅ День {date} закрыт")
    await callback.message.edit_text(
        f"✅ <b>День {date} закрыт</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
        ]),
        parse_mode="HTML"
    )
    await state.clear()

# View schedule
@router.callback_query(F.data == "admin_view_schedule")
async def admin_view_schedule(callback: CallbackQuery, state: FSMContext):
    """View schedule"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав доступа", show_alert=True)
        return
    
    await state.set_state(AdminStates.viewing_schedule)
    dates = await db.get_available_dates()
    
    if not dates:
        await callback.message.edit_text(
            "❌ Нет доступных дат",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")]
            ]),
            parse_mode="HTML"
        )
    else:
        keyboard = []
        for date in dates:
            keyboard.append([InlineKeyboardButton(text=date, callback_data=f"admin_schedule_date_{date}")])
        keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_menu")])
        await callback.message.edit_text(
            "<b>📋 Просмотр расписания</b>\n\n"
            "Выберите дату:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
            parse_mode="HTML"
        )
    
    await callback.answer()


# The following handlers were removed: admin_broadcast, process_broadcast, admin_export, admin_check_subs
# These features (broadcast/export/subscription check) were removed from the admin menu.

@router.callback_query(AdminStates.viewing_schedule, F.data.startswith("admin_schedule_date_"))
async def view_schedule_date(callback: CallbackQuery, state: FSMContext):
    """View schedule for specific date"""
    date = callback.data.replace("admin_schedule_date_", "")
    bookings = await db.get_bookings_by_date(date)
    
    message_text = f"<b>📋 Расписание на {date}</b>\n\n"
    
    if not bookings:
        message_text += "<i>Нет записей на этот день</i>"
    else:
        message_text += "<b>Записи:</b>\n"
        for i, booking in enumerate(bookings, 1):
            booking_id, user_id, name, contact, time = booking
            message_text += f"{i}. <b>{time}</b> - {name} ({contact})\n"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_view_schedule")]
    ])
    
    await callback.message.edit_text(
        message_text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()
