import os
from typing import List
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()

class Config:
    # Токен бота
    BOT_TOKEN = os.getenv('BOT_TOKEN')

    # ID модераторов
    MODERATOR_IDS = list(map(int, os.getenv('MODERATOR_IDS', '').split(',')))

    # Название бота с emoji
    BOT_NAME = "✨💅 NailMagic Palace 💎✨"
    BOT_DESCRIPTION = "Ваш идеальный маникюр и педикюр начинаются здесь!"

    # Цены на услуги
    PRICES = {
        'manicure': {'name': '💅 Маникюр', 'price': 1500},
        'pedicure': {'name': '🦶 Педикюр', 'price': 1500},
        'combo': {'name': '✨ Комбо (маникюр + педикюр)', 'price': 2500}
    }

    # Время работы салона
    WORKING_HOURS = {
        'start': 9,  # 9:00
        'end': 21    # 21:00
    }

    # Дни работы
    WORKING_DAYS = [0, 1, 2, 3, 4, 5, 6]  # Все дни недели (0-понедельник, 6-воскресенье)

    # Время напоминания (часы до записи)
    REMINDER_HOURS_BEFORE = 4

    # Лимиты
    MAX_REVIEW_LENGTH = 500
    MAX_APPOINTMENTS_PER_DAY = 10

    # Emoji для статусов
    STATUS_EMOJIS = {
        'pending': '⏳',
        'approved': '✅',
        'rejected': '❌',
        'completed': '🎉',
        'cancelled': '🚫'
    }

    # Тексты сообщений
    MESSAGES = {
        'welcome': f"""
✨✨✨ Добро пожаловать в {{bot_name}}! ✨✨✨

💖 *Ваш идеальный маникюр и педикюр начинаются здесь!* 💖

🌟 *Что я умею:*
📝 Записаться на услугу
💅 Показать услуги и цены
⭐ Оставить отзыв (только для клиентов)
📋 Посмотреть отзывы других
📅 Управлять своими записями

🎉 *Давайте создадим вашу идеальную красоту вместе!* 🎉
        """,

        'help': """
📋 *Помощь по использованию {bot_name}* 📋

✨ *Как записаться:*
1. Нажмите "📝 Записаться на услугу"
2. Выберите услугу
3. Укажите дату и время
4. Оставьте контактные данные
5. Ждите подтверждения от модератора

⭐ *Отзывы:*
- Оставлять отзывы могут только клиенты, посетившие процедуры
- Все отзывы проверяются на подлинность
- Рейтинг от 1 до 5 звезд

🔔 *Уведомления:*
- Вы получите уведомление за {reminder_hours} часа до записи
- Модераторы уведомляют о подтверждении/отказе

⏰ *Время работы:*
Ежедневно с {work_start}:00 до {work_end}:00

📞 *Контакты:*
По всем вопросам обращайтесь к нашему администратору!
        """,

        'appointment_created': """
🎉 *Заявка создана!* 🎉

Ваша заявка #{appointment_id} отправлена на модерацию.
Ожидайте подтверждения в течение 24 часов.

📋 *Детали записи:*
💅 Услуга: {service_name}
📅 Дата: {date}
👤 Имя: {name}
📞 Телефон: {phone}
💬 Комментарий: {comment}

💖 Спасибо за выбор {bot_name}! 💖
        """,

        'no_reviews_permission': """
😔 *Извините!* 😔

Оставлять отзывы могут только клиенты,
которые уже посетили наши процедуры.

💅 Запишитесь к нам и станьте частью нашей красивой семьи!
        """
    }

    @classmethod
    def get_service_text(cls, service_type: str) -> str:
        """Получить форматированный текст услуги"""
        service = cls.PRICES.get(service_type)
        if service:
            return f"{service['name']} - {service['price']}₽"
        return ""

# Проверка конфигурации
def validate_config():
    """Проверка корректности конфигурации"""
    if not Config.BOT_TOKEN:
        raise ValueError("BOT_TOKEN не найден в .env файле")

    if not Config.MODERATOR_IDS:
        print("⚠️ Предупреждение: MODERATOR_IDS не указаны")

    if Config.REMINDER_HOURS_BEFORE < 1:
        print("⚠️ Предупреждение: REMINDER_HOURS_BEFORE должно быть больше 0")

    return True

# Экспорт конфигурации
__all__ = ['Config', 'validate_config']
