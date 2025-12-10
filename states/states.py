from aiogram.fsm.state import StatesGroup, State

class AdminManageStates(StatesGroup):
    """
    Машина состояний для управления админами.
    """
    search_user = State()  # Поиск пользователя

class CreateEventStates(StatesGroup):
    """
    Машина состояний для создания нового мероприятия.
    """
    select_organizer = State()  # Выбор организатора (для супер-админа)
    title = State()             # Ввод названия
    description = State()       # Ввод описания
    date = State()              # Ввод даты
    time = State()              # Ввод времени
    duration = State()          # Продолжительность
    location = State()          # Место проведения
    max_participants = State()  # Лимит участников
    team_id = State()           # Выбор команды
    photos = State()            # Загрузка фото
    confirm = State()           # Подтверждение

class EditEventStates(StatesGroup):
    """
    Машина состояний для редактирования мероприятия.
    """
    selecting_event = State()
    select_field = State()      # Выбор поля для редактирования
    waiting_for_new_value = State() # Ввод нового значения
    
class BroadcastStates(StatesGroup):
    """
    Машина состояний для рассылки сообщений.
    """
    message = State()      # Ввод текста
    confirm = State()      # Подтверждение отправки