import os
from dotenv import load_dotenv

load_dotenv()

# --- Основные настройки ---

# Токен бота
BOT_TOKEN = os.getenv("BOT_TOKEN")

# ID супер-админа (твой Telegram ID)
# Если переменная не задана в .env, будет использован 0 (лучше задать свой ID)
SUPER_ADMIN_ID = int(os.getenv("SUPER_ADMIN_ID", "0"))

# --- Настройки базы данных ---

# Путь к базе данных (для Amvera используем /data, локально - просто файл)
DATABASE_PATH = os.getenv("DATABASE_PATH", "/data/database.db")

# Проверка: если папки /data нет (локальный запуск), сохраняем БД в корне проекта
if not os.path.exists("/data") and not DATABASE_PATH.startswith("database.db"):
    DATABASE_PATH = "database.db"
    
DATABASE_URL = f"sqlite+aiosqlite:///{DATABASE_PATH}"

# --- Настройки функционала ---

# !!! Эту часть забыли добавить в прошлый раз !!!
# Часы, за сколько до начала мероприятия отправлять напоминание.
# [24, 1] означает: напомнить за 24 часа (сутки) и за 1 час.
REMINDER_HOURS = [24, 1]