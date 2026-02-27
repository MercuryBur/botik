# FSM (Finite State Machine) states for user interactions
from aiogram.fsm.state import State, StatesGroup

class BookingStates(StatesGroup):
    """States for booking process"""
    waiting_for_service = State()
    waiting_for_date = State()
    waiting_for_time = State()
    waiting_for_name = State()
    waiting_for_contact = State()
    waiting_for_confirmation = State()

class AdminStates(StatesGroup):
    """States for admin panel"""
    admin_menu = State()
    adding_days = State()
    adding_days_times = State()
    adding_time = State()
    removing_time = State()
    canceling_booking = State()
    closing_day = State()
    viewing_schedule = State()
    viewing_schedule_date = State()
    removing_days = State()
    # service management states
    adding_service_name = State()
    adding_service_price = State()
    adding_service_photo = State()
    managing_services = State()
    broadcasting = State()
    exporting = State()
    checking_subscriptions = State()

class SubscriptionStates(StatesGroup):
    """States for subscription check"""
    checking_subscription = State()
