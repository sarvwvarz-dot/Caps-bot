from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart, Command

from database import get_db
from keyboards.reply import get_main_menu

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    """Обработка команды /start"""
    db = await get_db()
    
    user = await db.get_or_create_user(
        telegram_id=message.from_user.id,
        full_name=message.from_user.full_name,
        username=message.from_user.username
    )
    
    welcome_text = f"""
👋 Привет, {user.full_name}!

Добро пожаловать в бот мероприятий программы "Капитаны"!

Здесь ты можешь:
📋 Смотреть все мероприятия
📝 Записываться на интересные события
🔔 Получать напоминания

Используй меню ниже для навигации.
"""
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_menu(user.role)
    )


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def cmd_help(message: Message):
    """Справка по боту"""
    db = await get_db()
    user = await db.get_user(message.from_user.id)
    
    help_text = """
📚 **Справка по боту**

**Основные команды:**
/start - Запустить бота
/help - Показать эту справку

**Как пользоваться:**

1️⃣ **Посмотреть мероприятия**
   Нажми "📋 Все мероприятия"

2️⃣ **Записаться**
   Выбери мероприятие и нажми "✅ Записаться"

3️⃣ **Мои записи**
   Посмотри, куда ты записан

4️⃣ **Отменить запись**
   В карточке мероприятия нажми "❌ Отменить запись"

🔔 Бот пришлёт напоминание за 24 часа и за 1 час до начала!
"""
    
    if user and user.role in ["admin", "superadmin"]:
        help_text += """

**Для организаторов:**
➕ "Создать мероприятие" - создать новое событие
📊 "Мои мероприятия" - управление своими мероприятиями
"""
    
    await message.answer(help_text, parse_mode="Markdown")