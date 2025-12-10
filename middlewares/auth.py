from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject

from database import get_db


class AuthMiddleware(BaseMiddleware):
    """Middleware для автоматической регистрации пользователей"""
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        # Получаем пользователя из события
        user = None
        
        if isinstance(event, Message):
            user = event.from_user
        elif isinstance(event, CallbackQuery):
            user = event.from_user
        
        if user:
            db = await get_db()
            
            # Получаем или создаём пользователя в БД
            db_user = await db.get_or_create_user(
                telegram_id=user.id,
                full_name=user.full_name,
                username=user.username
            )
            
            # Добавляем пользователя в данные для хендлеров
            data['db_user'] = db_user
        
        return await handler(event, data)


class AdminCheckMiddleware(BaseMiddleware):
    """Middleware для проверки прав админа"""
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        db_user = data.get('db_user')
        
        if db_user:
            data['is_admin'] = db_user.role in ['admin', 'superadmin']
            data['is_superadmin'] = db_user.role == 'superadmin'
        else:
            data['is_admin'] = False
            data['is_superadmin'] = False
        
        return await handler(event, data)