import sys
from pathlib import Path

# ЭТИ СТРОКИ ЧИНЯТ ОШИБКУ ModuleNotFoundError
sys.path.insert(0, str(Path(__file__).parent.parent))

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from datetime import datetime
import asyncio

from database import get_db
from database.models import EventStatus
from keyboards.reply import (
    get_main_menu, 
    get_cancel_keyboard, 
    get_skip_keyboard,
    get_done_keyboard,
    get_confirm_keyboard
)
from keyboards.inline import (
    get_my_events_keyboard,
    get_event_card_keyboard,
    get_participants_keyboard,
    get_edit_event_keyboard,
    get_confirm_cancel_keyboard
)
from states.states import CreateEventStates, EditEventStates, BroadcastStates
from utils.helpers import format_event_card

router = Router()


# ==================== СОЗДАНИЕ МЕРОПРИЯТИЯ ====================

@router.message(F.text == "➕ Создать мероприятие")
async def start_create_event(message: Message, state: FSMContext):
    """Начало создания мероприятия"""
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    
    # Проверяем права
    if not user or user.role not in ["admin", "superadmin"]:
        await message.answer("❌ У вас нет прав для создания мероприятий")
        return
    
    await state.clear()
    await state.update_data(organizer_id=user.id, created_by_id=user.id)
    
    await message.answer(
        "📌 **Создание мероприятия**\n\n"
        "Шаг 1/9: Введите название мероприятия:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.title)


@router.message(CreateEventStates.title)
async def process_title(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    if len(message.text) > 200:
        await message.answer("❌ Название слишком длинное (макс. 200 символов)")
        return
    
    await state.update_data(title=message.text)
    
    await message.answer(
        "📝 Шаг 2/9: Введите описание мероприятия:\n\n"
        "_Расскажите подробнее: что будет, для кого, что взять с собой и т.д._",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.description)


@router.message(CreateEventStates.description)
async def process_description(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    await state.update_data(description=message.text)
    
    await message.answer(
        "📅 Шаг 3/9: Введите дату мероприятия:\n\n"
        "Формат: `ДД.ММ.ГГГГ`\n"
        "Пример: `25.03.2024`",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.date)


@router.message(CreateEventStates.date)
async def process_date(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    try:
        datetime.strptime(message.text.strip(), "%d.%m.%Y")
    except ValueError:
        await message.answer(
            "❌ Неверный формат даты\n"
            "Пример: `25.03.2024`",
            parse_mode="Markdown"
        )
        return
    
    await state.update_data(date=message.text.strip())
    
    await message.answer(
        "⏰ Шаг 4/9: Введите время начала:\n\n"
        "Формат: `ЧЧ:ММ`\n"
        "Пример: `14:30`",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.time)


@router.message(CreateEventStates.time)
async def process_time(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    try:
        datetime.strptime(message.text.strip(), "%H:%M")
    except ValueError:
        await message.answer(
            "❌ Неверный формат времени\n"
            "Пример: `14:30`",
            parse_mode="Markdown"
        )
        return
    
    await state.update_data(time=message.text.strip())
    
    await message.answer(
        "⏱ Шаг 5/9: Укажите продолжительность (в минутах):\n\n"
        "Пример: `90`\n"
        "_Можно пропустить_",
        reply_markup=get_skip_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.duration)


@router.message(CreateEventStates.duration)
async def process_duration(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    if message.text == "⏭ Пропустить":
        await state.update_data(duration=None)
    else:
        try:
            duration = int(message.text.strip())
            if duration <= 0 or duration > 1440:
                raise ValueError
            await state.update_data(duration=duration)
        except ValueError:
            await message.answer("❌ Введите число минут (от 1 до 1440)")
            return
    
    await message.answer(
        "📍 Шаг 6/9: Укажите место проведения:\n\n"
        "_Адрес, аудитория, ссылка на онлайн и т.д._",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.location)


@router.message(CreateEventStates.location)
async def process_location(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    await state.update_data(location=message.text)
    
    await message.answer(
        "👥 Шаг 7/9: Максимальное количество участников:\n\n"
        "Введите число или пропустите (без ограничений)",
        reply_markup=get_skip_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.max_participants)


@router.message(CreateEventStates.max_participants)
async def process_max_participants(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    if message.text == "⏭ Пропустить":
        await state.update_data(max_participants=None)
    else:
        try:
            max_p = int(message.text.strip())
            if max_p <= 0:
                raise ValueError
            await state.update_data(max_participants=max_p)
        except ValueError:
            await message.answer("❌ Введите положительное число")
            return
    
    await state.update_data(team_id=None)
    await ask_for_photos(message, state)


@router.callback_query(F.data.startswith("team_create:"))
async def process_team_selection(callback: CallbackQuery, state: FSMContext):
    team_data = callback.data.split(":")[1]
    if team_data == "none":
        await state.update_data(team_id=None)
    else:
        await state.update_data(team_id=int(team_data))
    
    await callback.message.delete()
    await ask_for_photos(callback.message, state)
    await callback.answer()


async def ask_for_photos(message: Message, state: FSMContext):
    await state.update_data(photos=[])
    
    await message.answer(
        "🖼 Шаг 9/9: Отправьте **одну фотографию** для афиши:\n\n"
        "_Или нажмите 'Пропустить', если фото не нужно_",
        reply_markup=get_skip_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(CreateEventStates.photos)


@router.message(CreateEventStates.photos, F.photo)
async def process_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(photos=[photo_id])
    await show_event_preview(message, state)


@router.message(CreateEventStates.photos)
async def process_photos_actions(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    if message.text == "⏭ Пропустить" or message.text == "✅ Готово":
        await state.update_data(photos=[])
        await show_event_preview(message, state)
    else:
        await message.answer("Отправьте фото или нажмите Пропустить")


async def show_event_preview(message: Message, state: FSMContext):
    """Предпросмотр"""
    data = await state.get_data()
    db = await get_db()
    
    team_name = "Нет"
    if data.get('team_id'):
        team = await db.get_team(data['team_id'])
        if team:
            team_name = team.name
    
    duration_text = f"{data.get('duration')} мин." if data.get('duration') else "Не указана"
    max_p_text = str(data.get('max_participants')) if data.get('max_participants') else "Без ограничений"
    
    preview = f"""
📋 **Предпросмотр афиши**

📌 **{data['title']}**

📝 {data['description']}

📅 Дата: {data['date']} в {data['time']}
📍 Место: {data['location']}

⏱ Длительность: {duration_text}
👥 Мест: {max_p_text}
🏷 Команда: {team_name}

---
Всё верно? Нажмите 'Подтвердить' для публикации.
"""
    
    photos = data.get("photos", [])
    
    if photos:
        await message.answer_photo(
            photo=photos[0],
            caption=preview,
            reply_markup=get_confirm_keyboard(),
            parse_mode="Markdown"
        )
    else:
        await message.answer(
            preview,
            reply_markup=get_confirm_keyboard(),
            parse_mode="Markdown"
        )
    
    await state.set_state(CreateEventStates.confirm)


@router.message(CreateEventStates.confirm)
async def confirm_creation(message: Message, state: FSMContext):
    """Финальное создание + УВЕДОМЛЕНИЕ ПОЛЬЗОВАТЕЛЕЙ"""
    if message.text == "❌ Отмена":
        await cancel_creation(message, state)
        return
    
    if message.text != "✅ Подтвердить":
        await message.answer("Нажмите '✅ Подтвердить' или '❌ Отмена'")
        return
    
    data = await state.get_data()
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    
    try:
        date_str = f"{data['date']} {data['time']}"
        event_datetime = datetime.strptime(date_str, "%d.%m.%Y %H:%M")
        
        event = await db.create_event(
            title=data['title'],
            description=data['description'],
            event_date=event_datetime,
            location=data['location'],
            organizer_id=data.get('organizer_id', user.id),
            created_by_id=data.get('created_by_id', user.id),
            team_id=data.get('team_id'),
            max_participants=data.get('max_participants'),
            duration_minutes=data.get('duration'),
            photos=data.get('photos')
        )
        
        await state.clear()
        
        await message.answer(
            f"✅ Мероприятие **{event.title}** успешно опубликовано!\n\n"
            f"ID: `{event.id}`",
            reply_markup=get_main_menu(user.role),
            parse_mode="Markdown"
        )

        # --- АВТОМАТИЧЕСКАЯ РАССЫЛКА ---
        users_list = await db.get_all_users()
        from bot import bot
        
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="👀 Посмотреть афишу", callback_data=f"event:{event.id}")
        ]])
        
        short_descr = event.description[:100] + "..." if len(event.description) > 100 else event.description
        
        # Используем HTML, чтобы не ломалось
        import html
        safe_title = html.escape(event.title)
        safe_descr = html.escape(short_descr)
        safe_loc = html.escape(event.location)
        
        count_sent = 0
        for u in users_list:
            if u.telegram_id < 0: continue # Пропускаем пустышки
                
            try:
                await bot.send_message(
                    u.telegram_id,
                    f"🆕 <b>Новое мероприятие!</b>\n\n"
                    f"📌 <b>{safe_title}</b>\n"
                    f"📅 {event.event_date.strftime('%d.%m')} в {event.event_date.strftime('%H:%M')}\n\n"
                    f"<i>{safe_descr}</i>\n\n"
                    f"📍 {safe_loc}",
                    reply_markup=kb,
                    parse_mode="HTML"
                )
                count_sent += 1
                await asyncio.sleep(0.05)
            except Exception:
                pass
                
    except Exception as e:
        await message.answer(f"❌ Ошибка при создании: {e}")
        await state.clear()


async def cancel_creation(message: Message, state: FSMContext):
    await state.clear()
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    await message.answer("❌ Создание отменено", reply_markup=get_main_menu(user.role if user else "user"))


# ==================== МОИ МЕРОПРИЯТИЯ ====================

@router.message(F.text == "📊 Мои мероприятия")
async def show_my_events(message: Message):
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    
    if not user or user.role not in ["admin", "superadmin"]:
        await message.answer("❌ У вас нет прав.")
        return
    
    events = await db.get_events_by_organizer(user.id)
    if not events:
        await message.answer("📊 У вас пока нет созданных мероприятий")
        return
    
    await message.answer(
        f"📊 **Ваши мероприятия** ({len(events)} шт.)\n"
        "🟢 - активно | 🔴 - отменено | ⚪ - завершено",
        reply_markup=get_my_events_keyboard(events),
        parse_mode="Markdown"
    )


@router.callback_query(F.data.startswith("my_event:"))
async def show_my_event_details(callback: CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    event = await db.get_event_with_details(event_id)
    if not event:
        await callback.answer("Не найдено", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    card_text = await format_event_card(event, db)
    
    has_photo = event.photos and len(event.photos) > 0
    keyboard = get_event_card_keyboard(
        event_id,
        is_registered=False,
        is_organizer=True,
        is_superadmin=(user.role == "superadmin"),
        registration_open=event.registration_open
    )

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
            await callback.message.answer(text=card_text, parse_mode="Markdown", reply_markup=keyboard)
            await callback.message.delete()
        else:
            await callback.message.edit_text(text=card_text, parse_mode="Markdown", reply_markup=keyboard)
    await callback.answer()


# ==================== УЧАСТНИКИ ====================

@router.callback_query(F.data.startswith("participants:"))
async def show_participants(callback: CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    event = await db.get_event(event_id)
    participants = await db.get_event_participants(event_id)
    
    if not participants:
        await callback.answer("Нет участников", show_alert=True)
        return
    
    await callback.message.delete()
    await callback.message.answer(
        f"👥 **Участники**\n📌 {event.title}\nВсего: {len(participants)} чел.",
        parse_mode="Markdown",
        reply_markup=get_participants_keyboard(event_id, participants)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("export_participants:"))
async def export_participants(callback: CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    event = await db.get_event(event_id)
    participants = await db.get_event_participants(event_id)
    
    text = f"📋 Участники: {event.title}\n"
    text += f"Дата: {event.event_date.strftime('%d.%m %H:%M')}\n\n"
    for i, user in enumerate(participants, 1):
        username = f"@{user.username}" if user.username else "-"
        text += f"{i}. {user.full_name} ({username})\n"
    
    await callback.message.answer(text)
    await callback.answer()


# ==================== РЕДАКТИРОВАНИЕ И ОТМЕНА ====================

@router.callback_query(F.data.startswith("edit_event:"))
async def edit_event_menu(callback: CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    await callback.message.delete()
    await callback.message.answer("✏️ **Редактирование**", reply_markup=get_edit_event_keyboard(event_id), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data.startswith("edit_field:"))
async def edit_field(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    await state.update_data(edit_event_id=int(parts[1]), edit_field=parts[2])
    await callback.message.edit_text("Введите новое значение:")
    await state.set_state(EditEventStates.select_field)
    await callback.answer()


@router.message(EditEventStates.select_field)
async def process_edit_value(message: Message, state: FSMContext):
    data = await state.get_data()
    event_id = data['edit_event_id']
    field = data['edit_field']
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    
    update_data = {}
    try:
        if field == "title": update_data['title'] = message.text
        elif field == "description": update_data['description'] = message.text
        elif field == "location": update_data['location'] = message.text
        elif field == "max_participants": 
            val = int(message.text)
            update_data['max_participants'] = val if val > 0 else None
        elif field == "date" or field == "time":
            event = await db.get_event(event_id)
            d = datetime.strptime(message.text, "%d.%m.%Y").date() if field == "date" else event.event_date.date()
            t = datetime.strptime(message.text, "%H:%M").time() if field == "time" else event.event_date.time()
            update_data['event_date'] = datetime.combine(d, t)
    except:
        await message.answer("Ошибка формата!")
        return
        
    await db.update_event(event_id, **update_data)
    await state.clear()
    await message.answer("✅ Обновлено", reply_markup=get_main_menu(user.role))


@router.callback_query(F.data.startswith("cancel_event:"))
async def cancel_event_confirm(callback: CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    await callback.message.delete()
    await callback.message.answer("⚠️ Точно отменить?", reply_markup=get_confirm_cancel_keyboard("event", event_id))
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_event:"))
async def perform_cancel(callback: CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    db = await get_db()
    event = await db.get_event(event_id)
    await db.update_event(event_id, status=EventStatus.CANCELLED)
    
    # Оповещение
    regs = await db.get_event_registrations(event_id)
    from bot import bot
    for r in regs:
        u = await db.get_user_by_id(r.user_id)
        if u:
            try: await bot.send_message(u.telegram_id, f"❌ Мероприятие отменено: {event.title}")
            except: pass
    await callback.message.edit_text("✅ Отменено")


@router.callback_query(F.data.startswith("close_reg:"))
async def close_reg(callback: CallbackQuery):
    await get_db()
    db = await get_db()
    await db.update_event(int(callback.data.split(":")[1]), registration_open=False)
    await callback.answer("Закрыто")


@router.callback_query(F.data.startswith("open_reg:"))
async def open_reg(callback: CallbackQuery):
    await get_db()
    db = await get_db()
    await db.update_event(int(callback.data.split(":")[1]), registration_open=True)
    await callback.answer("Открыто")


# ==================== ЛОКАЛЬНАЯ РАССЫЛКА ====================

@router.callback_query(F.data.startswith("broadcast_event:"))
async def start_local_broadcast(callback: CallbackQuery, state: FSMContext):
    await state.update_data(broadcast_event_id=int(callback.data.split(":")[1]))
    await callback.message.delete()
    await callback.message.answer("📢 Введите сообщение участникам:", parse_mode="Markdown")
    await state.set_state(BroadcastStates.message)
    await callback.answer()

@router.message(BroadcastStates.message)
async def process_broadcast_message(message: Message, state: FSMContext):
    data = await state.get_data()
    if data.get('broadcast_type') == "global": return
    await state.update_data(broadcast_message=message.text)
    await message.answer(f"📢 Отправить?\n\n{message.text}", reply_markup=get_confirm_keyboard(), parse_mode="Markdown")
    await state.set_state(BroadcastStates.confirm)

@router.message(BroadcastStates.confirm, F.text == "✅ Подтвердить")
async def broadcast_send_local(message: Message, state: FSMContext):
    data = await state.get_data()
    if data.get('broadcast_type') == "global": return
    
    event_id = data.get('broadcast_event_id')
    text = data.get('broadcast_message')
    db = await get_db()
    registrations = await db.get_event_registrations(event_id)
    event = await db.get_event(event_id)
    
    from bot import bot
    count = 0
    msg = await message.answer("📤 Отправка...")
    for reg in registrations:
        u = await db.get_user_by_id(reg.user_id)
        if u:
            try:
                await bot.send_message(u.telegram_id, f"📢 **Инфо**\nEvent: {event.title}\n\n{text}", parse_mode="Markdown")
                count += 1
            except: pass
            
    await state.clear()
    user = await db.get_user(message.from_user.id)
    await msg.edit_text(f"✅ Доставлено {count} участникам!", reply_markup=get_main_menu(user.role))