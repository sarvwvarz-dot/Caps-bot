import sys
from pathlib import Path
import html  # Добавили для безопасного форматирования текста

# Добавляем родительскую директорию в path для корректного импорта модулей
sys.path.insert(0, str(Path(__file__).parent.parent))

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

from database import get_db
from keyboards.inline import (
    get_superadmin_menu,
    get_admins_list_keyboard,
    get_user_search_results
)
from states.states import AdminManageStates, CreateEventStates, BroadcastStates

router = Router()


# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================

async def is_superadmin(telegram_id: int) -> bool:
    """Проверка прав супер-администратора"""
    db = await get_db()
    user = await db.get_user(telegram_id)
    return user and user.role == "superadmin"


# ==================== ГЛАВНОЕ МЕНЮ ====================

@router.message(F.text == "👑 Панель супер-админа")
async def superadmin_panel(message: Message):
    """Вход в панель"""
    if not await is_superadmin(message.from_user.id):
        await message.answer("❌ Доступ запрещён")
        return
    
    await message.answer(
        "👑 <b>Панель супер-администратора</b>\n\n"
        "Выберите действие:",
        reply_markup=get_superadmin_menu(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "sa:menu")
async def sa_menu(callback: CallbackQuery):
    """Возврат в меню"""
    if not await is_superadmin(callback.from_user.id): return
    
    await callback.message.edit_text(
        "👑 <b>Панель супер-администратора</b>\n\n"
        "Выберите действие:",
        reply_markup=get_superadmin_menu(),
        parse_mode="HTML"
    )
    await callback.answer()


# ==================== УПРАВЛЕНИЕ АДМИНАМИ ====================

@router.callback_query(F.data == "sa:admins")
async def manage_admins(callback: CallbackQuery):
    if not await is_superadmin(callback.from_user.id): return
    
    db = await get_db()
    admins = await db.get_all_admins()
    
    await callback.message.edit_text(
        f"👤 <b>Управление администраторами</b>\n\n"
        f"Всего админов: {len(admins)}",
        reply_markup=get_admins_list_keyboard(admins),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "add_admin")
async def add_admin_start(callback: CallbackQuery, state: FSMContext):
    if not await is_superadmin(callback.from_user.id): return
    
    await callback.message.edit_text(
        "🔍 <b>Добавление администратора</b>\n\n"
        "Введите <b>имя</b> или <b>@username</b> пользователя.\n\n"
        "Если пользователь ещё не пользовался ботом, мы добавим его в список ожидания.",
        parse_mode="HTML"
    )
    await state.set_state(AdminManageStates.search_user)
    await callback.answer()


@router.message(AdminManageStates.search_user)
async def search_user_for_admin(message: Message, state: FSMContext):
    """Поиск пользователя для выдачи прав админа"""
    if not await is_superadmin(message.from_user.id):
        await state.clear()
        return
    
    query = message.text.strip()
    db = await get_db()
    
    # 1. Поиск в существующей базе
    users = await db.search_users_by_name(query)
    
    if users:
        await message.answer(
            f"🔍 Найдено пользователей: {len(users)}\n\n"
            "Выберите, кого сделать админом:",
            reply_markup=get_user_search_results(users, "make_admin")
        )
        return
    
    # 2. Если не нашли, предлагаем добавить в "Оффлайн/Пендинг" список
    clean_username = query.replace("@", "").strip()
    
    if not clean_username:
        await message.answer("❌ Вы ввели пустую строку. Попробуйте снова.")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"➕ Добавить @{clean_username}",
            callback_data=f"add_pending:{clean_username}"
        )],
        [InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="sa:admins"
        )]
    ])
    
    # Используем HTML, чтобы подчеркивания в никах не ломали разметку
    await message.answer(
        f"❌ Пользователь не найден в базе бота.\n\n"
        f"Добавить <b>@{html.escape(clean_username)}</b> в список будущих админов?\n"
        f"Права будут выданы автоматически, когда он нажмет /start.",
        reply_markup=keyboard,
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("add_pending:"))
async def add_pending_admin(callback: CallbackQuery):
    """Добавить в список ожидания"""
    username = callback.data.split(":")[1]
    db = await get_db()
    await db.add_pending_admin(username)
    
    await callback.message.edit_text(
        f"✅ Пользователь <b>@{html.escape(username)}</b> добавлен в список ожидания!\n"
        f"Он станет админом при первом входе.",
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("make_admin:"))
async def make_admin(callback: CallbackQuery):
    """Сделать пользователя админом (существующего)"""
    user_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    user = await db.get_user_by_id(user_id)
    if user:
        await db.update_user(user.telegram_id, role="admin")
        safe_name = html.escape(user.full_name)
        await callback.message.edit_text(f"✅ <b>{safe_name}</b> теперь администратор!", parse_mode="HTML")
        
        try:
            from bot import bot
            await bot.send_message(user.telegram_id, "🎉 Вам выданы права администратора!")
        except: pass
    
    await callback.answer()


@router.callback_query(F.data.startswith("admin_info:"))
async def admin_info(callback: CallbackQuery):
    """Карточка админа с возможностью удаления"""
    user_id = int(callback.data.split(":")[1])
    db = await get_db()
    user = await db.get_user_by_id(user_id)
    
    if not user:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    events = await db.get_events_by_organizer(user.id)
    
    btn_text = "🔻 Снять права админа" if user.role == "admin" else "Это супер-админ"
    cb_data = f"remove_admin:{user.id}" if user.role == "admin" else "noop"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=btn_text, callback_data=cb_data)],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="sa:admins")]
    ])
    
    username_text = f"@{user.username}" if user.username else "нет username"
    # Экранируем спецсимволы в именах для HTML
    safe_name = html.escape(user.full_name)
    safe_username = html.escape(username_text)
    
    await callback.message.edit_text(
        f"👤 <b>{safe_name}</b>\n\n"
        f"Username: {safe_username}\n"
        f"Роль: {user.role}\n"
        f"Мероприятий: {len(events)}\n"
        f"Зарегистрирован: {user.created_at.strftime('%d.%m.%Y')}",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("remove_admin:"))
async def remove_admin(callback: CallbackQuery):
    """Снять права админа (понизить до user)"""
    user_id = int(callback.data.split(":")[1])
    db = await get_db()
    
    user = await db.get_user_by_id(user_id)
    if user and user.role != "superadmin":
        await db.update_user(user.telegram_id, role="user")
        safe_name = html.escape(user.full_name)
        await callback.message.edit_text(
            f"✅ Права администратора сняты с <b>{safe_name}</b>.\n"
            f"Он теперь обычный пользователь.",
            parse_mode="HTML"
        )
    else:
        await callback.answer("Нельзя снять супер-админа!", show_alert=True)


# ==================== УПРАВЛЕНИЕ КОМАНДАМИ ====================

@router.callback_query(F.data == "sa:teams")
async def manage_teams(callback: CallbackQuery):
    await callback.message.edit_text(
        "👥 <b>Управление командами</b>\n\n"
        "Функция будет реализована в следующих обновлениях.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад", callback_data="sa:menu")]
        ]),
        parse_mode="HTML"
    )
    await callback.answer()


# ==================== СОЗДАНИЕ ДЛЯ ДРУГОГО (ГЛАВНАЯ ЧАСТЬ) ====================

@router.callback_query(F.data == "sa:create_for")
async def create_for_other(callback: CallbackQuery, state: FSMContext):
    """Шаг 1: Ввод юзернейма"""
    await callback.message.edit_text(
        "🔍 <b>Создание от имени другого</b>\n\n"
        "Введите <b>@username</b> человека, который будет организатором:",
        parse_mode="HTML"
    )
    await state.set_state(CreateEventStates.select_organizer)
    await callback.answer()


@router.message(CreateEventStates.select_organizer)
async def search_organizer(message: Message, state: FSMContext):
    """Шаг 2: Поиск или предложение создать Placeholder"""
    if not await is_superadmin(message.from_user.id):
        await state.clear()
        return
    
    query = message.text.replace("@", "").strip()
    if not query:
        await message.answer("❌ Пустой запрос.")
        return

    db = await get_db()
    
    # 1. Ищем существующих
    users = await db.search_users_by_name(query)
    if users:
        await message.answer(
            f"🔍 Найдено: {len(users)}\nВыберите пользователя:",
            reply_markup=get_user_search_results(users, "select_org")
        )
        return
    
    # 2. Не нашли - используем HTML чтобы избежать ошибки
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"➕ Создать профиль @{query}",
            callback_data=f"create_placeholder:{query}"
        )],
        [InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="sa:menu"
        )]
    ])
    
    # ВОТ ЗДЕСЬ БЫЛА ОШИБКА, ТЕПЕРЬ HTML
    safe_query = html.escape(query)
    await message.answer(
        f"❌ Пользователь <b>@{safe_query}</b> еще не запускал бота.\n\n"
        "Вы можете создать для него <b>Виртуальный профиль</b>.\n"
        "Вы сможете создать мероприятие прямо сейчас.\n"
        f"Как только реальный <b>@{safe_query}</b> нажмет /start, он автоматически получит доступ к этому мероприятию.",
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("create_placeholder:"))
async def create_placeholder_org(callback: CallbackQuery, state: FSMContext):
    """Создание виртуального юзера"""
    username = callback.data.split(":")[1]
    db = await get_db()
    superadmin = await db.get_user(callback.from_user.id)
    
    # Создаем фейк-юзера
    fake_user = await db.create_placeholder_user(username)
    
    await state.update_data(
        organizer_id=fake_user.id,
        created_by_id=superadmin.id
    )
    
    safe_user = html.escape(username)
    await callback.message.edit_text(
        f"✅ Виртуальный профиль <b>@{safe_user}</b> создан!\n"
        f"Права админа выданы.\n\n"
        f"📌 <b>Создание мероприятия</b>\n"
        f"Шаг 1/9: Введите название мероприятия:",
        parse_mode="HTML"
    )
    await state.set_state(CreateEventStates.title)


@router.callback_query(F.data.startswith("select_org:"))
async def select_org_existing(callback: CallbackQuery, state: FSMContext):
    """Выбор уже существующего юзера"""
    user_id = int(callback.data.split(":")[1])
    
    db = await get_db()
    organizer = await db.get_user_by_id(user_id)
    superadmin = await db.get_user(callback.from_user.id)
    
    if organizer.role == "user":
        await db.update_user(organizer.telegram_id, role="admin")
    
    await state.update_data(
        organizer_id=organizer.id,
        created_by_id=superadmin.id
    )
    
    safe_name = html.escape(organizer.full_name)
    await callback.message.edit_text(
        f"✅ Организатор: <b>{safe_name}</b>\n\n"
        f"📌 <b>Создание мероприятия</b>\n"
        f"Шаг 1/9: Введите название мероприятия:",
        parse_mode="HTML"
    )
    await state.set_state(CreateEventStates.title)
    await callback.answer()


# ==================== СТАТИСТИКА И РАССЫЛКА ====================

@router.callback_query(F.data == "sa:stats")
async def show_stats(callback: CallbackQuery):
    if not await is_superadmin(callback.from_user.id): return
    
    db = await get_db()
    users = await db.get_all_users()
    admins = await db.get_all_admins()
    events = await db.get_active_events()
    
    reg_count = 0
    for e in events:
        regs = await db.get_event_registrations(e.id)
        reg_count += len(regs)
        
    await callback.message.edit_text(
        f"📊 <b>Статистика</b>\n\n"
        f"👥 Пользователей: {len(users)}\n"
        f"🛠 Админов: {len(admins)}\n"
        f"📅 Активных мероприятий: {len(events)}\n"
        f"📝 Всего записей: {reg_count}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="sa:menu")]]),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "sa:broadcast")
async def broadcast_start(callback: CallbackQuery, state: FSMContext):
    """Начало глобальной рассылки"""
    if not await is_superadmin(callback.from_user.id): return
    
    await state.update_data(broadcast_type="global")
    
    await callback.message.edit_text(
        "📢 <b>Глобальная рассылка</b>\n\n"
        "Это сообщение получат <b>ВСЕ</b> пользователи бота.\n"
        "Введите текст:",
        parse_mode="HTML"
    )
    await state.set_state(BroadcastStates.message)
    await callback.answer()


@router.message(BroadcastStates.message)
async def process_global_message_input(message: Message, state: FSMContext):
    data = await state.get_data()
    if data.get('broadcast_type') != "global": return

    from keyboards.reply import get_confirm_keyboard
    await state.update_data(broadcast_message=message.text)
    
    # Для самого сообщения рассылки лучше не экранировать текст принудительно, 
    # чтобы админ мог использовать свои теги, но здесь просто выводим как есть
    await message.answer(
        f"📢 <b>Предпросмотр (ГЛОБАЛЬНАЯ РАССЫЛКА)</b>\n\n{html.escape(message.text)}\n\n"
        "Отправить ВСЕМ пользователям?",
        reply_markup=get_confirm_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(BroadcastStates.confirm)


@router.message(BroadcastStates.confirm, F.text == "✅ Подтвердить")
async def broadcast_confirm_global(message: Message, state: FSMContext):
    data = await state.get_data()
    if data.get('broadcast_type') != "global": return
    if not await is_superadmin(message.from_user.id): return
    
    text = data['broadcast_message']
    db = await get_db()
    users = await db.get_all_users()
    from bot import bot
    
    sent = 0
    wait_msg = await message.answer(f"🚀 Запускаю рассылку на {len(users)} пользователей...")
    
    for u in users:
        try:
            if u.telegram_id < 0: continue # Пропускаем пустышки
            await bot.send_message(u.telegram_id, f"📢 <b>ВАЖНОЕ СООБЩЕНИЕ</b>\n\n{text}", parse_mode="Markdown")
            sent += 1
        except: pass
            
    await state.clear()
    await wait_msg.edit_text(f"✅ Глобальная рассылка завершена!\nУспешно доставлено: {sent}")


@router.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await cb.answer()