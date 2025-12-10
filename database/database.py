import os
import random
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select
from typing import Optional, List
from datetime import datetime, timedelta

from .models import Base, User, Event, Registration, Team, EventStatus, PendingAdmin
from config import DATABASE_URL, SUPER_ADMIN_ID

class Database:
    def __init__(self):
        os.makedirs("data", exist_ok=True)
        self.engine = create_async_engine(DATABASE_URL, echo=False)
        self.session_factory = async_sessionmaker(
            self.engine, 
            class_=AsyncSession, 
            expire_on_commit=False
        )

    async def init(self):
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    # --- Pending Admins (Очередь) ---
    async def add_pending_admin(self, username: str):
        clean = username.replace("@", "").strip().lower()
        async with self.session_factory() as session:
            existing = await session.execute(select(PendingAdmin).where(PendingAdmin.username == clean))
            if existing.scalar_one_or_none(): return
            session.add(PendingAdmin(username=clean))
            await session.commit()

    async def check_and_delete_pending(self, username: str) -> bool:
        if not username: return False
        clean = username.replace("@", "").strip().lower()
        async with self.session_factory() as session:
            result = await session.execute(select(PendingAdmin).where(PendingAdmin.username == clean))
            pending = result.scalar_one_or_none()
            if pending:
                await session.delete(pending)
                await session.commit()
                return True
            return False

    # --- Создание пользователя с "Магией" слияния ---

    async def create_user(self, telegram_id: int, full_name: str, username: Optional[str] = None) -> User:
        async with self.session_factory() as session:
            # Роль по умолчанию
            role = "user"
            
            # 1. Если это ID Супер-админа
            if telegram_id == SUPER_ADMIN_ID:
                role = "superadmin"
            
            # 2. ПРОВЕРКА НА СЛИЯНИЕ (Магия)
            # Если юзернейм существует, проверяем, нет ли для него "пустышки" (Placeholder)
            # Пустышки имеют отрицательный telegram_id
            if username:
                clean_username = username.replace("@", "").strip()
                # Ищем пользователя с таким юзернеймом и отрицательным ID
                placeholder_q = await session.execute(
                    select(User).where(
                        (User.username.ilike(clean_username)) & 
                        (User.telegram_id < 0)
                    )
                )
                placeholder = placeholder_q.scalar_one_or_none()
                
                if placeholder:
                    # УРА! Нашли созданный суперадмином профиль.
                    # Обновляем его реальными данными
                    placeholder.telegram_id = telegram_id
                    placeholder.full_name = full_name
                    placeholder.is_active = True
                    # Роль оставляем ту, которую задал суперадмин (скорее всего admin)
                    await session.commit()
                    await session.refresh(placeholder)
                    return placeholder

            # 3. Если слияния не было, проверяем список ожидания админов
            if username and await self.check_and_delete_pending(username):
                role = "admin"
            
            # 4. Создаем нового пользователя как обычно
            user = User(
                telegram_id=telegram_id,
                full_name=full_name,
                username=username,
                role=role
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user

    async def create_placeholder_user(self, username: str) -> User:
        """Создает 'фейкового' пользователя, чтобы повесить на него событие"""
        clean = username.replace("@", "").strip()
        
        # Генерируем уникальный отрицательный ID
        # (используем timestamp, чтобы был уникальным)
        dummy_id = int(datetime.utcnow().timestamp() * -100) 
        # Если случайно 0 или положительный - делаем отрицательным
        if dummy_id >= 0: dummy_id = -random.randint(1000, 999999)
        
        async with self.session_factory() as session:
            user = User(
                telegram_id=dummy_id,
                full_name=f"@{clean} (ожидание входа)",
                username=clean,
                role="admin", # Сразу даем админа
                is_active=False
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user

    async def get_or_create_user(self, telegram_id: int, full_name: str, username: Optional[str] = None) -> User:
        user = await self.get_user(telegram_id)
        if not user:
            user = await self.create_user(telegram_id, full_name, username)
        return user

    # --- Стандартные методы поиска и получения ---

    async def get_user(self, telegram_id: int) -> Optional[User]:
        async with self.session_factory() as session:
            result = await session.execute(select(User).where(User.telegram_id == telegram_id))
            return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: int) -> Optional[User]:
        async with self.session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            return result.scalar_one_or_none()

    async def update_user(self, telegram_id: int, **kwargs) -> Optional[User]:
        async with self.session_factory() as session:
            result = await session.execute(select(User).where(User.telegram_id == telegram_id))
            user = result.scalar_one_or_none()
            if user:
                for key, value in kwargs.items():
                    if hasattr(user, key): setattr(user, key, value)
                await session.commit()
                await session.refresh(user)
            return user

    async def get_all_admins(self) -> List[User]:
        async with self.session_factory() as session:
            result = await session.execute(select(User).where(User.role.in_(["admin", "superadmin"])))
            return list(result.scalars().all())

    async def get_all_users(self) -> List[User]:
        async with self.session_factory() as session:
            result = await session.execute(select(User))
            return list(result.scalars().all())

    async def search_users_by_name(self, query: str) -> List[User]:
        clean_query = query.replace("@", "").strip()
        async with self.session_factory() as session:
            result = await session.execute(
                select(User).where(
                    (User.full_name.ilike(f"%{query}%")) |
                    (User.username.ilike(f"%{clean_query}%"))
                )
            )
            return list(result.scalars().all())

    # --- Events / Teams / Regs (Без изменений) ---

    async def create_team(self, name: str, description: Optional[str] = None) -> Team:
        async with self.session_factory() as session:
            team = Team(name=name, description=description)
            session.add(team)
            await session.commit()
            await session.refresh(team)
            return team
    
    async def get_team(self, team_id: int) -> Optional[Team]:
        async with self.session_factory() as session:
            result = await session.execute(select(Team).where(Team.id == team_id))
            return result.scalar_one_or_none()

    async def create_event(self, **kwargs) -> Event:
        async with self.session_factory() as session:
            event = Event(**kwargs)
            session.add(event)
            await session.commit()
            await session.refresh(event)
            return event

    async def get_event(self, event_id: int) -> Optional[Event]:
        async with self.session_factory() as session:
            result = await session.execute(select(Event).where(Event.id == event_id))
            return result.scalar_one_or_none()

    async def get_active_events(self) -> List[Event]:
        async with self.session_factory() as session:
            result = await session.execute(
                select(Event)
                .where(Event.status == EventStatus.ACTIVE)
                .where(Event.event_date >= datetime.utcnow())
                .order_by(Event.event_date)
            )
            return list(result.scalars().all())

    async def get_events_by_organizer(self, organizer_id: int) -> List[Event]:
        async with self.session_factory() as session:
            result = await session.execute(
                select(Event).where(Event.organizer_id == organizer_id).order_by(Event.event_date.desc())
            )
            return list(result.scalars().all())

    async def update_event(self, event_id: int, **kwargs) -> Optional[Event]:
        async with self.session_factory() as session:
            result = await session.execute(select(Event).where(Event.id == event_id))
            event = result.scalar_one_or_none()
            if event:
                for key, value in kwargs.items():
                    if hasattr(event, key): setattr(event, key, value)
                await session.commit()
                await session.refresh(event)
            return event

    async def get_events_for_reminder(self, hours_before: int) -> List[Event]:
        async with self.session_factory() as session:
            now = datetime.utcnow()
            target_time = now + timedelta(hours=hours_before)
            time_window = timedelta(minutes=30)
            result = await session.execute(
                select(Event)
                .where(Event.status == EventStatus.ACTIVE)
                .where(Event.event_date >= target_time - time_window)
                .where(Event.event_date <= target_time + time_window)
            )
            return list(result.scalars().all())

    async def get_event_with_details(self, event_id: int) -> Optional[Event]:
        async with self.session_factory() as session:
            result = await session.execute(select(Event).where(Event.id == event_id))
            event = result.scalar_one_or_none()
            if event:
                await session.refresh(event, ["organizer", "team", "registrations"])
            return event

    async def get_event_registrations(self, event_id: int) -> List[Registration]:
        async with self.session_factory() as session:
            result = await session.execute(select(Registration).where(Registration.event_id == event_id, Registration.status == "confirmed"))
            return list(result.scalars().all())

    async def get_event_participants(self, event_id: int) -> List[User]:
        async with self.session_factory() as session:
            result = await session.execute(select(User).join(Registration).where(Registration.event_id == event_id, Registration.status == "confirmed"))
            return list(result.scalars().all())

    async def register_for_event(self, user_id: int, event_id: int) -> Optional[Registration]:
        async with self.session_factory() as session:
            existing = await session.execute(select(Registration).where(Registration.user_id == user_id, Registration.event_id == event_id, Registration.status == "confirmed"))
            if existing.scalar_one_or_none(): return None
            registration = Registration(user_id=user_id, event_id=event_id)
            session.add(registration)
            await session.commit()
            await session.refresh(registration)
            return registration

    async def is_registered(self, user_id: int, event_id: int) -> bool:
        async with self.session_factory() as session:
            result = await session.execute(select(Registration).where(Registration.user_id == user_id, Registration.event_id == event_id, Registration.status == "confirmed"))
            return result.scalar_one_or_none() is not None

    async def cancel_registration(self, user_id: int, event_id: int) -> bool:
        async with self.session_factory() as session:
            result = await session.execute(select(Registration).where(Registration.user_id == user_id, Registration.event_id == event_id, Registration.status == "confirmed"))
            registration = result.scalar_one_or_none()
            if registration:
                registration.status = "cancelled"
                await session.commit()
                return True
            return False

    async def get_user_registrations(self, user_id: int) -> List[Registration]:
        async with self.session_factory() as session:
            result = await session.execute(select(Registration).where(Registration.user_id == user_id, Registration.status == "confirmed"))
            registrations = list(result.scalars().all())
            for reg in registrations: await session.refresh(reg, ["event"])
            return registrations

db = Database()
async def get_db() -> Database:
    return db