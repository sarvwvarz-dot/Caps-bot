from datetime import datetime
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from database.models import Event
    from database.database import Database

# Названия месяцев на русском
MONTHS_RU = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря"
}

# Названия дней недели
WEEKDAYS_RU = {
    0: "понедельник", 1: "вторник", 2: "среда", 3: "четверг",
    4: "пятница", 5: "суббота", 6: "воскресенье"
}

def escape_markdown(text: str) -> str:
    """Экранирование специальных символов Markdown"""
    if not text:
        return ""
    # Экранируем основные символы, которые ломают Markdown Legacy
    special_chars = ['_', '*', '`', '[', ']']
    for char in special_chars:
        text = text.replace(char, f'\\{char}')
    return text

def format_date_ru(dt: datetime) -> str:
    """Форматирование даты на русском языке"""
    day = dt.day
    month = MONTHS_RU[dt.month]
    weekday = WEEKDAYS_RU[dt.weekday()]
    time = dt.strftime("%H:%M")
    
    return f"{day} {month} ({weekday}) в {time}"

def format_duration(minutes: int) -> str:
    """Форматирование продолжительности"""
    if minutes < 60:
        return f"{minutes} мин."
    
    hours = minutes // 60
    mins = minutes % 60
    
    if mins == 0:
        if hours == 1:
            return "1 час"
        elif hours in [2, 3, 4]:
            return f"{hours} часа"
        else:
            return f"{hours} часов"
    else:
        return f"{hours} ч. {mins} мин."

async def format_event_card(event: "Event", db: "Database") -> str:
    """Форматирование карточки мероприятия"""
    
    # Получаем организатора
    organizer = await db.get_user_by_id(event.organizer_id)
    organizer_name = escape_markdown(organizer.full_name if organizer else "Неизвестно")
    organizer_username = f"@{escape_markdown(organizer.username)}" if organizer and organizer.username else ""
    
    # Получаем команду
    team_name = ""
    if event.team_id:
        team = await db.get_team(event.team_id)
        if team:
            safe_team = escape_markdown(team.name)
            team_name = f"🏷 Команда: {safe_team}\n"
    
    # Получаем количество участников
    participants = await db.get_event_participants(event.id)
    participants_count = len(participants)
    
    # Формируем информацию о местах
    if event.max_participants:
        places_left = event.max_participants - participants_count
        if places_left > 0:
            places_text = f"👥 Участники: {participants_count}/{event.max_participants} (осталось {places_left} мест)"
        else:
            places_text = f"👥 Участники: {participants_count}/{event.max_participants} (мест нет)"
    else:
        places_text = f"👥 Участники: {participants_count} (без ограничений)"
    
    # Продолжительность
    duration_text = ""
    if event.duration_minutes:
        duration_text = f"⏱ Продолжительность: {format_duration(event.duration_minutes)}\n"
    
    # Статус регистрации
    reg_status = "🟢 Регистрация открыта" if event.registration_open else "🔴 Регистрация закрыта"
    
    # Статус мероприятия
    status_emoji = {
        "active": "",
        "cancelled": "❌ ОТМЕНЕНО\n\n",
        "completed": "✅ ЗАВЕРШЕНО\n\n"
    }.get(event.status, "")
    
    # Экранируем пользовательские данные
    title = escape_markdown(event.title)
    description = escape_markdown(event.description)
    location = escape_markdown(event.location)
    
    card = f"""
{status_emoji}📌 **{title}**

📝 {description}

📅 {format_date_ru(event.event_date)}
{duration_text}📍 {location}

{team_name}👤 Организатор: {organizer_name} {organizer_username}

{places_text}
{reg_status}
"""
    return card.strip()