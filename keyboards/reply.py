from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove


def get_main_menu(role: str = "user") -> ReplyKeyboardMarkup:
    """Главное меню в зависимости от роли"""
    
    buttons = [
        [KeyboardButton(text="📋 Все мероприятия")],
        [KeyboardButton(text="📝 Мои записи")],
    ]
    
    if role in ["admin", "superadmin"]:
        buttons.append([KeyboardButton(text="➕ Создать мероприятие")])
        buttons.append([KeyboardButton(text="📊 Мои мероприятия")])
    
    if role == "superadmin":
        buttons.append([KeyboardButton(text="👑 Панель супер-админа")])
    
    buttons.append([KeyboardButton(text="ℹ️ Помощь")])
    
    return ReplyKeyboardMarkup(
        keyboard=buttons,
        resize_keyboard=True
    )


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True
    )


def get_skip_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⏭ Пропустить")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )


def get_confirm_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Подтвердить")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )


def get_done_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Готово")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )


remove_keyboard = ReplyKeyboardRemove()