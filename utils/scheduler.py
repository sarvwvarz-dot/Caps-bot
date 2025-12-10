import asyncio
import logging
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import REMINDER_HOURS

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def send_reminders(bot, db):
    """Отправка напоминаний о мероприятиях"""
    try:
        now = datetime.utcnow()
        
        for hours in REMINDER_HOURS:
            # Ищем мероприятия, которые начнутся через hours часов (±15 минут)
            target_time = now + timedelta(hours=hours)
            
            events = await db.get_events_for_reminder(hours)
            
            for event in events:
                # Проверяем, что мероприятие активно
                if event.status != "active":
                    continue
                
                # Получаем участников
                participants = await db.get_event_participants(event.id)
                
                # Формируем сообщение
                if hours == 24:
                    time_text = "завтра"
                elif hours == 1:
                    time_text = "через 1 час"
                else:
                    time_text = f"через {hours} часов"
                
                reminder_text = (
                    f"🔔 **Напоминание!**\n\n"
                    f"Мероприятие **{event.title}** начнётся {time_text}!\n\n"
                    f"📅 {event.event_date.strftime('%d.%m.%Y в %H:%M')}\n"
                    f"📍 {event.location}\n\n"
                    f"Не опаздывайте! 😊"
                )
                
                # Отправляем каждому участнику
                sent_count = 0
                for user in participants:
                    try:
                        await bot.send_message(
                            user.telegram_id,
                            reminder_text,
                            parse_mode="Markdown"
                        )
                        sent_count += 1
                        # Небольшая задержка, чтобы не спамить
                        await asyncio.sleep(0.1)
                    except Exception as e:
                        logger.warning(f"Failed to send reminder to {user.telegram_id}: {e}")
                
                if sent_count > 0:
                    logger.info(f"Sent {sent_count} reminders for event {event.id}")
    
    except Exception as e:
        logger.error(f"Error in send_reminders: {e}")


async def check_completed_events(db):
    """Проверка и отметка завершённых мероприятий"""
    try:
        # Здесь можно добавить логику для автоматической отметки
        # завершённых мероприятий
        pass
    except Exception as e:
        logger.error(f"Error in check_completed_events: {e}")


def setup_scheduler(bot, db):
    """Настройка планировщика задач"""
    
    # Проверка напоминаний каждые 15 минут
    scheduler.add_job(
        send_reminders,
        IntervalTrigger(minutes=15),
        args=[bot, db],
        id='send_reminders',
        replace_existing=True
    )
    
    # Проверка завершённых мероприятий каждый час
    scheduler.add_job(
        check_completed_events,
        IntervalTrigger(hours=1),
        args=[db],
        id='check_completed',
        replace_existing=True
    )
    
    scheduler.start()
    logger.info("Scheduler started")


def shutdown_scheduler():
    """Остановка планировщика"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")