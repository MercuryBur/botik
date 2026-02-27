# 📊 Структура и описание проекта

## 🏗️ Полная структура проекта

```
manicure_bot/
│
├── 📄 bot.py                    # Главный файл приложения
│   └── Инициализация бота, диспетчера, управление жизненным циклом
│
├── ⚙️ config.py                 # Конфигурация и константы
│   └── Токены, ID администратора, канала, рабочее время, прайсы
│
├── 📋 requirements.txt          # Зависимости проекта
│   ├── aiogram==3.3.0
│   ├── aiosqlite==0.19.0
│   ├── python-dotenv==1.0.0
│   └── APScheduler==3.10.4
│
├── 📝 README.md                 # Полная документация
├── 🚀 QUICKSTART.md            # Быстрый старт
├── .env.example                 # Пример переменных окружения
├── .gitignore                   # Git исключения
│
├── 📁 database/
│   ├── __init__.py
│   └── db.py                    # 🗄️ Работа с SQLite БД
│       ├── Database class
│       ├── init_db() - инициализация таблиц
│       ├── Методы управления рабочими часами
│       ├── Методы управления бронированиями
│       ├── Методы управления напоминаниями
│       └── Методы статистики и отчетов
│
├── 📁 handlers/
│   ├── __init__.py
│   ├── user.py                  # 👥 Обработчики команд пользователя
│   │   ├── cmd_start() - запуск бота
│   │   ├── back_to_menu() - возврат в меню
│   │   ├── show_prices() - показать прайсы
│   │   ├── show_portfolio() - показать портфолио
│   │   ├── check_subscription() - проверить подписку
│   │   ├── start_booking() - начало процесса бронирования
│   │   ├── select_date() - выбор даты
│   │   ├── select_time() - выбор времени
│   │   ├── input_name() - ввод имени
│   │   ├── input_contact() - ввод Instagram
│   │   ├── confirm_booking() - подтверждение записи
│   │   ├── cancel_booking_request() - запрос отмены
│   │   └── confirm_cancel_booking() - подтверждение отмены
│   │
│   ├── admin.py                 # 👑 Обработчики админ-панели
│   │   ├── is_admin() - проверка админа
│   │   ├── admin_menu() - главное меню админа
│   │   ├── admin_add_days() - добавление рабочих дней
│   │   ├── process_add_days() - обработка добавления дней
│   │   ├── admin_manage_times() - управление временем
│   │   ├── admin_cancel_booking() - отмена записи клиента
│   │   ├── admin_close_day() - закрытие дня
│   │   ├── admin_view_schedule() - просмотр расписания
│   │   ├── admin_manage_services() - управление услугами (добавление/удаление)
│   │   └── view_schedule_date() - просмотр по дате
│   │
│   └── scheduler.py             # ⏰ Планировщик напоминаний
│       ├── start_scheduler() - запуск APScheduler
│       ├── stop_scheduler() - остановка scheduler
│       ├── schedule_reminder() - планирование напоминания
│       ├── send_reminder() - отправка напоминания
│       ├── cancel_reminder() - отмена напоминания
│       └── restore_reminders() - восстановление при старте
│
└── 📁 utils/
    ├── __init__.py
    ├── keyboards.py             # ⌨️ Inline-клавиатуры и кнопки
    │   ├── get_main_menu() - главное меню
    │   ├── get_dates_keyboard() - список доступных дат
    │   ├── get_times_keyboard() - выбор времени
    │   ├── get_confirmation_keyboard() - подтверждение
    │   ├── get_channel_check_keyboard() - проверка подписки
    │   ├── get_portfolio_keyboard() - портфолио
    │   ├── get_admin_menu() - админ меню
    │   └── Прочие вспомогательные клавиатуры
    │
    ├── states.py                # 🔄 FSM состояния
    │   ├── BookingStates
    │   │   ├── waiting_for_date
    │   │   ├── waiting_for_time
    │   │   ├── waiting_for_name
    │   │   ├── waiting_for_contact
    │   │   └── waiting_for_confirmation
    │   ├── AdminStates
    │   │   ├── admin_menu
    │   │   ├── adding_days
    │   │   ├── removing_time
    │   │   ├── canceling_booking
    │   │   └── Прочие статусы
    │   └── SubscriptionStates
    │       └── checking_subscription
    │
    └── helpers.py               # 🛠️ Вспомогательные функции
        ├── get_next_month_dates() - даты на месяц
        ├── format_booking_message() - форматирование сообщения
        ├── format_admin_notification() - уведомление админу
        ├── format_schedule_message() - сообщение расписания
        ├── format_prices_message() - сообщение прайсов
        ├── validate_contact() - проверка Instagram
        └── validate_name() - проверка имени
```

## 🗄️ Схема базы данных SQLite

### Таблица: working_hours
```sql
CREATE TABLE working_hours (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,              -- Дата (ДД.МММ.ГГГГ)
    time TEXT NOT NULL,              -- Время (ЧЧ:МММ)
    is_available BOOLEAN DEFAULT 1,  -- Доступен ли слот
    is_closed BOOLEAN DEFAULT 0,     -- Закрыт ли день
    UNIQUE(date, time)               -- Уникальность дата+время
);
```

### Таблица: bookings
```sql
CREATE TABLE bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,        -- ID пользователя
    user_name TEXT NOT NULL,         -- Имя клиента
    contact TEXT NOT NULL,           -- Контакт (Instagram)
    date TEXT NOT NULL,              -- Дата записи
    time TEXT NOT NULL,              -- Время записи
    created_at TIMESTAMP,            -- Время создания записи
    UNIQUE(user_id, date, time)      -- Один пользователь = одна запись
);
```

### Таблица: reminders
```sql
CREATE TABLE reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,        -- ID пользователя
    booking_id INTEGER NOT NULL,     -- ID записи
    reminder_time TIMESTAMP NOT NULL,-- Время напоминания
    sent BOOLEAN DEFAULT 0,          -- Отправлено ли
    FOREIGN KEY(booking_id)          -- Связь с bookings
);
```

### Таблица: subscription_status
```sql
CREATE TABLE subscription_status (
    user_id INTEGER PRIMARY KEY,     -- ID пользователя
    is_subscribed BOOLEAN DEFAULT 0, -- Подписан ли на канал
    checked_at TIMESTAMP             -- Когда проверено
);
```

## 🎯 Основные функции по модулям

### bot.py - Главное приложение
- Инициализация Bot и Dispatcher
- Подключение маршрутизаторов (routers)
- Управление жизненным циклом (on_startup, on_shutdown)
- Инициализация БД и планировщика
- Основной цикл polling

### config.py - Конфигурация
- BOT_TOKEN: Токен бота
- ADMIN_ID: ID администратора
- CHANNEL_ID: ID канала для подписки
- CHANNEL_LINK: Ссылка на канал
- WORKING_HOURS: Рабочее время (по умолчанию)
- REMINDER_HOURS: Напоминание за X часов (24 часа)
- PRICES: Прайс-лист услуг

### database/db.py - Работа с БД
Основные методы:
- `init_db()` - создание таблиц
- `add_working_hours(date, time)` - добавление рабочего времени
- `get_available_dates()` - получение доступных дат
- `get_available_times(date)` - получение доступного времени
- `book_slot()` - бронирование слота
- `cancel_booking()` - отмена записи
- `get_user_booking()` - получение записи пользователя
- `add_reminder()` - добавление напоминания
- `get_active_bookings_for_reminders()` - для восстановления при старте

### handlers/user.py - Обработчики пользователя
Процесс бронирования:
1. `/start` или кнопка "Записаться"
2. Выбор даты (BookingStates.waiting_for_date)
3. Выбор времени (BookingStates.waiting_for_time)
4. Ввод имени (BookingStates.waiting_for_name)
5. Ввод Instagram (BookingStates.waiting_for_contact)
6. Подтверждение (BookingStates.waiting_for_confirmation)
7. Сохранение в БД и уведомление

Дополнительные функции:
- Проверка подписки на канал (getChatMember)
- Просмотр прайсов (без FSM)
- Просмотр портфолио (без FSM)
- Отмена записи

### handlers/admin.py - Админ-панель
Доступно только для пользователя с ID = ADMIN_ID:
- Добавление рабочих дней
- Управление временными слотами
- Отмена записей клиентов
- Закрытие дней
- Просмотр расписания по датам

### handlers/scheduler.py - Напоминания
Использует APScheduler (AsyncIOScheduler):
- Планирование напоминаний за 24 часа
- Отправка уведомлений
- Отмена напоминаний при отмене записи
- Восстановление при перезапуске бота

## 📤 Процесс обработки записи

```
1. Пользователь отправляет /start
   ↓
2. Проверка подписки на канал (getChatMember)
   ├─ Если не подписан → показать кнопку подписки
   └─ Если подписан → показать главное меню
   ↓
3. Пользователь выбирает "Записаться на маникюр"
   ↓
4. Проверка: есть ли уже запись у пользователя?
   ├─ Если есть → показать ошибку
   └─ Если нет → начать процесс бронирования
   ↓
5. FSM: Выбор даты (waiting_for_date)
   ↓
6. FSM: Выбор времени (waiting_for_time)
   ↓
7. FSM: Ввод имени (waiting_for_name)
   ├─ Валидация: минимум 2 символа, без цифр
   └─ Если ошибка → повторить ввод
   ↓
8. FSM: Ввод Instagram (waiting_for_contact)
   ├─ Валидация: корректный Instagram
   └─ Если ошибка → повторить ввод
   ↓
9. FSM: Подтверждение (waiting_for_confirmation)
   ├─ Если отмена → вернуться в меню
   └─ Если подтверждение:
      ├─ Сохранить в БД (bookings)
      ├─ Отметить слот как недоступный
      ├─ Получить booking_id
      ├─ Планировать напоминание (если > 24 часов)
      ├─ Отправить уведомление администратору
      ├─ Отправить сообщение в канал с новым расписанием
      └─ Показать подтверждение
```

## 🔔 Процесс напоминаний

```
При создании записи:
1. Рассчитать время напоминания (дата+время записи - 24 часа)
2. Проверить, что время напоминания в будущем
3. Сохранить в таблице reminders
4. Добавить задачу в APScheduler с DateTrigger
5. При наступлении времени → отправить сообщение пользователю

При отмене записи:
1. Удалить запись из bookings
2. Удалить все напоминания в reminders для этой записи
3. Удалить задачу из планировщика

При перезапуске бота:
1. Получить все активные записи (в будущем)
2. Для каждой записи проверить, есть ли уже напоминание
3. Если напоминание в будущем → добавить в планировщик
4. Если напоминание в прошлом → отметить как отправленное
```

## 📝 Примеры сообщений

### Успешная запись
```
✅ Ваша запись подтверждена!

Детали:
👤 Имя: Виктория
� Instagram: @username
📅 Дата: 01.03.2026
⏰ Время: 15:00

Спасибо за вашу запись! Ждём вас в указанное время.
```

### Напоминание за 24 часа
```
🔔 Напоминание

Напоминаем, что вы записаны на наращивание ресниц завтра в 15:00.

Ждём вас 💅
```

### Уведомление администратору
```
📋 Новая запись на маникюр

👤 Клиент: Виктория
� Instagram: @username
📅 Дата: 01.03.2026
⏰ Время: 15:00

Дата/время создания: 26.02.2026 14:30
```

## ✨ Особенности реализации

1. **FSM для управления состояниями** - Все переходы через четкие состояния
2. **Асинхронность** - Использование async/await для неблокирующих операций
3. **APScheduler** - Надежное планирование напоминаний
4. **SQLite** - Легкая в использовании и развертыванию БД
5. **HTML-форматирование** - Красивые и информативные сообщения
6. **Модульная архитектура** - Легко расширяемый и поддерживаемый код
7. **Обработка ошибок** - Graceful error handling с информацией пользователю
8. **Валидация** - Проверка Instagram, имен, дат

---

**Дата создания:** 26 февраля 2026  
**Версия:** 1.0.0
