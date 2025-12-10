from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InputMediaPhoto

from database import get_db
from keyboards.inline import (
    get_events_keyboard, 
    get_event_card_keyboard,
    get_my_registrations_keyboard,
    # Новые импорты
    get_event_format_keyboard,
    get_event_feed_keyboard
)
from utils.helpers import format_event_card

router = Router()


# ==================== ВЫБОР ФОРМАТА ====================

@router.message(F.text == "📋 Все мероприятия")
async def show_all_events(message: Message):
    """Шаг 1: Показать меню выбора формата просмотра"""
    db = await get_db()
    # Проверяем, есть ли вообще активные мероприятия
    events = await db.get_active_events()
    
    if not events:
        await message.answer("😔 Пока нет активных мероприятий")
        return
    
    await message.answer(
        "📊 **Как отобразить мероприятия?**\n\n"
        "Выберите удобный формат:",
        reply_markup=get_event_format_keyboard(),
        parse_mode="Markdown"
    )


@router.callback_query(F.data == "back_to_event_format")
async def back_to_event_format(callback: CallbackQuery):
    """Вернуться к выбору формата из режима просмотра"""
    # Удаляем сообщение с карточкой/списком, чтобы не мусорить
    await callback.message.delete()
    
    await callback.message.answer(
        "📊 **Как отобразить мероприятия?**\n\n"
        "Выберите удобный формат:",
        reply_markup=get_event_format_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


# ==================== РЕЖИМ 1: СПИСОК (Как раньше) ====================

@router.callback_query(F.data == "events_format:list")
async def show_events_list(callback: CallbackQuery):
    """Показать мероприятия списком"""
    db = await get_db()
    events = await db.get_active_events()
    
    # Удаляем меню выбора
    await callback.message.delete()
    
    if not events:
        await callback.message.answer("😔 Пока нет активных мероприятий")
        return
    
    await callback.message.answer(
        f"📅 **Афиша мероприятий** ({len(events)} шт.)\n\nВыбери мероприятие:",
        reply_markup=get_events_keyboard(events),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("events_page:"))
async def events_pagination(callback: CallbackQuery):
    """Пагинация списка мероприятий"""
    page = int(callback.data.split(":")[1])
    db = await get_db()
    events = await db.get_active_events()
    
    try:
        await callback.message.edit_reply_markup(
            reply_markup=get_events_keyboard(events, page)
        )
    except Exception:
        pass
    await callback.answer()


# ==================== РЕЖИМ 2: ЛЕНТА (Feed) ====================

@router.callback_query(F.data == "events_format:feed")
async def start_event_feed(callback: CallbackQuery):
    """Запустить режим ленты (показать 0-й элемент)"""
    db = await get_db()
    events = await db.get_active_events()
    
    if not events:
        await callback.answer("Мероприятий нет", show_alert=True)
        return
        
    # Начинаем с 0 индекса
    await show_feed_event(callback, events, 0, db)
    await callback.answer()


@router.callback_query(F.data.startswith("event_feed:"))
async def navigate_event_feed(callback: CallbackQuery):
    """Листание ленты"""
    try:
        index = int(callback.data.split(":")[1])
    except ValueError:
        await callback.answer("Ошибка навигации", show_alert=True)
        return
        
    db = await get_db()
    events = await db.get_active_events()
    
    # Проверка на выход за границы списка
    if not events:
        await callback.answer("Список мероприятий пуст", show_alert=True)
        return

    # Если индекс вышел за пределы (например, мероприятие удалили)
    if index < 0: 
        index = 0
    elif index >= len(events):
        index = len(events) - 1
        
    await show_feed_event(callback, events, index, db)
    await callback.answer()


async def show_feed_event(callback: CallbackQuery, events: list, index: int, db):
    """Отображение конкретной карточки в ленте"""
    event_obj = events[index]
    
    # Подгружаем детали (автора, команду, регистрации), чтобы format_event_card сработал корректно
    event = await db.get_event_with_details(event_obj.id)
    if not event:
        # На случай если get_active_events вернул ID, которого уже нет (редкость)
        await callback.message.answer("Ошибка: мероприятие не найдено")
        return

    # Получаем данные о пользователе и регистрации
    user = await db.get_user(callback.from_user.id)
    is_registered = False
    if user:
        is_registered = await db.is_registered(user.id, event.id)

    # Формируем текст
    card_text = await format_event_card(event, db)
    
    # Формируем клавиатуру ЛЕНТЫ
    keyboard = get_event_feed_keyboard(
        index=index,
        total=len(events),
        event_id=event.id,
        is_registered=is_registered,
        registration_open=event.registration_open
    )

    # Логика отправки: Удаляем старое -> Шлем новое
    # Это предотвращает ошибки редактирования медиа (текст <-> фото)
    try:
        await callback.message.delete()
    except Exception:
        pass 

    has_photo = event.photos and len(event.photos) > 0
    
    if has_photo:
        await callback.message.answer_photo(
            photo=event.photos[0],
            caption=card_text,
            parse_mode="Markdown",
            reply_markup=keyboard
        )
    else:
        await callback.message.answer(
            text=card_text,
            parse_mode="Markdown",
            reply_markup=keyboard
        )


# ==================== ПРОСМОТР ИЗ СПИСКА (Старый хендлер) ====================

@router.callback_query(F.data.startswith("event:"))
async def show_event(callback: CallbackQuery):
    """Показать карточку мероприятия (при клике из СПИСКА)"""
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    event = await db.get_event_with_details(event_id)
    if not event:
        await callback.answer("Мероприятие не найдено", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    is_registered = await db.is_registered(user.id, event_id)
    
    is_organizer_or_god = (event.organizer_id == user.id) or (user.role == "superadmin")
    is_superadmin = user.role == "superadmin"
    
    card_text = await format_event_card(event, db)
    
    keyboard = get_event_card_keyboard(
        event_id,
        is_registered,
        is_organizer=is_organizer_or_god,
        is_superadmin=is_superadmin,
        registration_open=event.registration_open
    )
    
    has_photo = event.photos and len(event.photos) > 0
    if has_photo:
        await callback.message.answer_photo(
            photo=event.photos[0],
            caption=card_text,
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        await callback.message.delete()
    else:
        if callback.message.photo:
            await callback.message.answer(
                text=card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
            await callback.message.delete()
        else:
            await callback.message.edit_text(
                text=card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
    
    await callback.answer()


@router.callback_query(F.data == "back_to_events")
async def back_to_events(callback: CallbackQuery):
    """Вернуться к СПИСКУ мероприятий"""
    db = await get_db()
    events = await db.get_active_events()
    
    text = f"📅 **Афиша мероприятий** ({len(events)} шт.)\n\nВыбери мероприятие:" if events else "😔 Пока нет активных мероприятий"
    markup = get_events_keyboard(events) if events else None

    await callback.message.delete()
    await callback.message.answer(
        text=text,
        reply_markup=markup,
        parse_mode="Markdown"
    )
    await callback.answer()


# ==================== ЛОГИКА РЕГИСТРАЦИИ (Без изменений) ====================

@router.callback_query(F.data.startswith("register:"))
async def register_for_event(callback: CallbackQuery):
    """Записаться на мероприятие"""
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    user = await db.get_user(callback.from_user.id)
    event = await db.get_event_with_details(event_id)
    
    if not event:
        await callback.answer("Мероприятие не найдено", show_alert=True)
        return
    
    if not event.registration_open:
        await callback.answer("Регистрация закрыта", show_alert=True)
        return
    
    if event.max_participants:
        registrations = await db.get_event_registrations(event_id)
        if len(registrations) >= event.max_participants:
            await callback.answer("Все места заняты 😔", show_alert=True)
            return
    
    registration = await db.register_for_event(user.id, event_id)
    
    if registration:
        await callback.answer("✅ Вы записаны на мероприятие!", show_alert=True)
        
        # Обновляем карточку (Примечание: вернется к стандартной клавиатуре списка,
        # так как мы не меняем логику этой функции согласно ТЗ)
        card_text = await format_event_card(event, db)
        keyboard = get_event_card_keyboard(
            event_id,
            is_registered=True,
            is_organizer=False,
            is_superadmin=user.role == "superadmin",
            registration_open=event.registration_open
        )
        
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
        else:
            await callback.message.edit_text(
                text=card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
        
        # Уведомляем организатора
        organizer = await db.get_user_by_id(event.organizer_id)
        if organizer and organizer.telegram_id != user.telegram_id:
            try:
                from bot import bot
                username_text = f"@{user.username}" if user.username else "нет username"
                await bot.send_message(
                    organizer.telegram_id,
                    f"🎉 Новая запись на мероприятие!\n\n"
                    f"**{event.title}**\n"
                    f"Участник: {user.full_name}\n"
                    f"Username: {username_text}",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
    else:
        await callback.answer("Вы уже записаны", show_alert=True)


@router.callback_query(F.data.startswith("unregister:"))
async def unregister_from_event(callback: CallbackQuery):
    """Отменить запись"""
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    user = await db.get_user(callback.from_user.id)
    event = await db.get_event_with_details(event_id)
    
    success = await db.cancel_registration(user.id, event_id)
    
    if success:
        await callback.answer("❌ Запись отменена", show_alert=True)
        
        card_text = await format_event_card(event, db)
        keyboard = get_event_card_keyboard(
            event_id,
            is_registered=False,
            is_organizer=False,
            is_superadmin=user.role == "superadmin",
            registration_open=event.registration_open
        )
        
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
        else:
            await callback.message.edit_text(
                text=card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
    else:
        await callback.answer("Вы не были записаны", show_alert=True)


@router.message(F.text == "📝 Мои записи")
async def show_my_registrations(message: Message):
    """Показать мои записи"""
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    
    if not user:
        user = await db.get_or_create_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    
    registrations = await db.get_user_registrations(user.id)
    
    if not registrations:
        await message.answer("📝 У вас пока нет записей на мероприятия")
        return
    
    events_info = []
    for reg in registrations:
        if reg.event and reg.event.status == "active":
            events_info.append(reg)
    
    if not events_info:
        await message.answer("📝 У вас нет активных записей")
        return
    
    await message.answer(
        f"📝 **Ваши записи** ({len(events_info)} шт.)\n\nВыберите мероприятие:",
        reply_markup=get_my_registrations_keyboard(events_info),
        parse_mode="Markdown"
    )


@router.callback_query(F.data == "closed")
async def registration_closed(callback: CallbackQuery):
    """Регистрация закрыта"""
    await callback.answer("Регистрация на это мероприятие закрыта", show_alert=True)

@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    """Пустой callback"""
    await callback.answer()