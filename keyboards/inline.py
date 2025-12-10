from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from typing import List, Optional
from datetime import datetime


def get_events_keyboard(events: list, page: int = 0, per_page: int = 5) -> InlineKeyboardMarkup:
    """Клавиатура со списком мероприятий"""
    builder = InlineKeyboardBuilder()
    
    start = page * per_page
    end = start + per_page
    page_events = events[start:end]
    
    for event in page_events:
        date_str = event.event_date.strftime("%d.%m %H:%M")
        builder.row(
            InlineKeyboardButton(
                text=f"📅 {date_str} | {event.title[:30]}",
                callback_data=f"event:{event.id}"
            )
        )
    
    # Пагинация
    nav_buttons = []
    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="◀️", callback_data=f"events_page:{page-1}")
        )
    if end < len(events):
        nav_buttons.append(
            InlineKeyboardButton(text="▶️", callback_data=f"events_page:{page+1}")
        )
    
    if nav_buttons:
        builder.row(*nav_buttons)
    
    return builder.as_markup()


def get_event_card_keyboard(
    event_id: int, 
    is_registered: bool = False,
    is_organizer: bool = False,
    is_superadmin: bool = False,
    registration_open: bool = True
) -> InlineKeyboardMarkup:
    """Клавиатура карточки мероприятия"""
    builder = InlineKeyboardBuilder()
    
    if is_organizer or is_superadmin:
        # Кнопки организатора
        builder.row(
            InlineKeyboardButton(
                text="👥 Участники",
                callback_data=f"participants:{event_id}"
            )
        )
        builder.row(
            InlineKeyboardButton(
                text="✏️ Редактировать",
                callback_data=f"edit_event:{event_id}"
            ),
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data=f"cancel_event:{event_id}"
            )
        )
        builder.row(
            InlineKeyboardButton(
                text="📢 Рассылка участникам",
                callback_data=f"broadcast_event:{event_id}"
            )
        )
        if registration_open:
            builder.row(
                InlineKeyboardButton(
                    text="🔒 Закрыть регистрацию",
                    callback_data=f"close_reg:{event_id}"
                )
            )
        else:
            builder.row(
                InlineKeyboardButton(
                    text="🔓 Открыть регистрацию",
                    callback_data=f"open_reg:{event_id}"
                )
            )
    else:
        # Кнопки пользователя
        if registration_open:
            if is_registered:
                builder.row(
                    InlineKeyboardButton(
                        text="❌ Отменить запись",
                        callback_data=f"unregister:{event_id}"
                    )
                )
            else:
                builder.row(
                    InlineKeyboardButton(
                        text="✅ Записаться",
                        callback_data=f"register:{event_id}"
                    )
                )
        else:
            builder.row(
                InlineKeyboardButton(
                    text="🔒 Регистрация закрыта",
                    callback_data="closed"
                )
            )
    
    builder.row(
        InlineKeyboardButton(
            text="◀️ Назад к списку",
            callback_data="back_to_events"
        )
    )
    
    return builder.as_markup()


def get_my_events_keyboard(events: list) -> InlineKeyboardMarkup:
    """Мои мероприятия (для организатора)"""
    builder = InlineKeyboardBuilder()
    
    for event in events:
        status_emoji = {
            "active": "🟢",
            "cancelled": "🔴",
            "completed": "⚪"
        }.get(event.status, "⚪")
        
        date_str = event.event_date.strftime("%d.%m")
        builder.row(
            InlineKeyboardButton(
                text=f"{status_emoji} {date_str} | {event.title[:25]}",
                callback_data=f"my_event:{event.id}"
            )
        )
    
    return builder.as_markup()


def get_participants_keyboard(event_id: int, participants: list) -> InlineKeyboardMarkup:
    """Список участников"""
    builder = InlineKeyboardBuilder()
    
    for i, user in enumerate(participants, 1):
        name = user.full_name[:20]
        builder.row(
            InlineKeyboardButton(
                text=f"{i}. {name}",
                callback_data=f"user_info:{user.id}"
            )
        )
    
    builder.row(
        InlineKeyboardButton(
            text="📋 Экспорт списка",
            callback_data=f"export_participants:{event_id}"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"event:{event_id}"
        )
    )
    
    return builder.as_markup()


def get_edit_event_keyboard(event_id: int) -> InlineKeyboardMarkup:
    """Клавиатура редактирования мероприятия"""
    builder = InlineKeyboardBuilder()
    
    buttons = [
        ("📌 Название", f"edit_field:{event_id}:title"),
        ("📝 Описание", f"edit_field:{event_id}:description"),
        ("📅 Дата", f"edit_field:{event_id}:date"),
        ("⏰ Время", f"edit_field:{event_id}:time"),
        ("📍 Место", f"edit_field:{event_id}:location"),
        ("👥 Лимит", f"edit_field:{event_id}:max_participants"),
    ]
    
    for text, callback in buttons:
        builder.row(InlineKeyboardButton(text=text, callback_data=callback))
    
    builder.row(
        InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"event:{event_id}"
        )
    )
    
    return builder.as_markup()


def get_teams_keyboard(teams: list, action: str = "select") -> InlineKeyboardMarkup:
    """Клавиатура выбора команды"""
    builder = InlineKeyboardBuilder()
    
    for team in teams:
        builder.row(
            InlineKeyboardButton(
                text=f"👥 {team.name}",
                callback_data=f"team_{action}:{team.id}"
            )
        )
    
    builder.row(
        InlineKeyboardButton(
            text="⏭ Без команды",
            callback_data=f"team_{action}:none"
        )
    )
    
    return builder.as_markup()


def get_confirm_cancel_keyboard(action: str, target_id: int) -> InlineKeyboardMarkup:
    """Подтверждение действия"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text="✅ Да",
            callback_data=f"confirm_{action}:{target_id}"
        ),
        InlineKeyboardButton(
            text="❌ Нет",
            callback_data=f"cancel_{action}_action:{target_id}"
        )
    )
    
    return builder.as_markup()


def get_superadmin_menu() -> InlineKeyboardMarkup:
    """Меню супер-админа"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text="👤 Управление админами",
            callback_data="sa:admins"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="👥 Управление командами",
            callback_data="sa:teams"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="➕ Создать от имени другого",
            callback_data="sa:create_for"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="📊 Статистика",
            callback_data="sa:stats"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="📢 Глобальная рассылка",
            callback_data="sa:broadcast"
        )
    )
    
    return builder.as_markup()


def get_admins_list_keyboard(admins: list) -> InlineKeyboardMarkup:
    """Список админов"""
    builder = InlineKeyboardBuilder()
    
    for admin in admins:
        role_emoji = "👑" if admin.role == "superadmin" else "🛠"
        builder.row(
            InlineKeyboardButton(
                text=f"{role_emoji} {admin.full_name}",
                callback_data=f"admin_info:{admin.id}"
            )
        )
    
    builder.row(
        InlineKeyboardButton(
            text="➕ Добавить админа",
            callback_data="add_admin"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="◀️ Назад",
            callback_data="sa:menu"
        )
    )
    
    return builder.as_markup()


def get_user_search_results(users: list, action: str = "make_admin") -> InlineKeyboardMarkup:
    """Результаты поиска пользователей"""
    builder = InlineKeyboardBuilder()
    
    for user in users[:10]:
        username = f"@{user.username}" if user.username else ""
        builder.row(
            InlineKeyboardButton(
                text=f"{user.full_name} {username}",
                callback_data=f"{action}:{user.id}"
            )
        )
    
    builder.row(
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="sa:admins"
        )
    )
    
    return builder.as_markup()


def get_my_registrations_keyboard(registrations: list) -> InlineKeyboardMarkup:
    """Мои записи"""
    builder = InlineKeyboardBuilder()
    
    for reg in registrations:
        # Нужно загрузить event для каждой регистрации
        if hasattr(reg, 'event') and reg.event:
            date_str = reg.event.event_date.strftime("%d.%m %H:%M")
            title = reg.event.title[:25]
        else:
            date_str = "?"
            title = "?"
        
        builder.row(
            InlineKeyboardButton(
                text=f"📅 {date_str} | {title}",
                callback_data=f"event:{reg.event_id}"
            )
        )
    
    return builder.as_markup()
# --- ВСТАВИТЬ В КОНЕЦ ФАЙЛА keyboards/inline.py ---

def get_event_format_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора формата отображения"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text="📄 Списком",
            callback_data="events_format:list"
        ),
        InlineKeyboardButton(
            text="📰 Лентой",
            callback_data="events_format:feed"
        )
    )
    
    return builder.as_markup()


def get_event_feed_keyboard(
    index: int,
    total: int,
    event_id: int,
    is_registered: bool,
    registration_open: bool = True
) -> InlineKeyboardMarkup:
    """Клавиатура для режима ленты (Feed)"""
    builder = InlineKeyboardBuilder()
    
    # 1. Ряд навигации (стрелки и счетчик)
    nav_buttons = []
    
    # Кнопка "Предыдущее"
    if index > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="◀️", callback_data=f"event_feed:{index-1}")
        )
    else:
        # Пустышка для сохранения верстки (опционально)
        # nav_buttons.append(InlineKeyboardButton(text="⏹", callback_data="noop"))
        pass
        
    # Кнопка счетчика (неактивная)
    nav_buttons.append(
        InlineKeyboardButton(text=f"{index + 1}/{total}", callback_data="noop")
    )
    
    # Кнопка "Следующее"
    if index < total - 1:
        nav_buttons.append(
            InlineKeyboardButton(text="▶️", callback_data=f"event_feed:{index+1}")
        )
    
    builder.row(*nav_buttons)
    
    # 2. Ряд кнопок действия (копируем логику стандартной карточки для юзера)
    if registration_open:
        if is_registered:
            builder.row(
                InlineKeyboardButton(
                    text="❌ Отменить запись",
                    callback_data=f"unregister:{event_id}"
                )
            )
        else:
            builder.row(
                InlineKeyboardButton(
                    text="✅ Записаться",
                    callback_data=f"register:{event_id}"
                )
            )
    else:
        builder.row(
            InlineKeyboardButton(
                text="🔒 Регистрация закрыта",
                callback_data="closed"
            )
        )
        
    # 3. Кнопка возврата к выбору формата
    builder.row(
        InlineKeyboardButton(
            text="🔙 Назад",
            callback_data="back_to_event_format"
        )
    )
    
    return builder.as_markup()