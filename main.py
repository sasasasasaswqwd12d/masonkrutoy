import os
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional
from dotenv import load_dotenv

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from telegram.constants import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
BOT_TOKEN = os.getenv('BOT_TOKEN')
MODERATOR_IDS = list(map(int, os.getenv('MODERATOR_IDS', '').split(','))) if os.getenv('MODERATOR_IDS') else []

# Название бота с emoji
BOT_NAME = "✨💅 NailMagic Palace 💎✨"

# Состояния для ConversationHandler
(
    CHOOSING_SERVICE,
    ENTERING_DATE,
    ENTERING_NAME,
    ENTERING_PHONE,
    ENTERING_COMMENT,
    WAITING_REVIEW_TEXT
) = range(6)

# Цены услуг
PRICES = {
    'manicure': {'name': '💅 Маникюр', 'price': 1500, 'emoji': '💅'},
    'pedicure': {'name': '🦶 Педикюр', 'price': 1500, 'emoji': '🦶'},
    'combo': {'name': '✨ Комбо (маникюр + педикюр)', 'price': 2500, 'emoji': '✨'}
}

# База данных в памяти
class Database:
    def __init__(self):
        self.appointments = {}
        self.reviews = []
        self.clients = set()
        self.user_data = {}
        self.next_id = 1
        self.appointment_id_counter = 1

    def add_appointment(self, user_id: int, service_type: str, date_str: str,
                       name: str, phone: str, comment: str) -> int:
        appointment_id = self.appointment_id_counter
        service_info = PRICES.get(service_type, PRICES['manicure'])

        self.appointments[appointment_id] = {
            'id': appointment_id,
            'user_id': user_id,
            'service_type': service_type,
            'service_name': service_info['name'],
            'date': date_str,
            'name': name,
            'phone': phone,
            'comment': comment,
            'status': 'pending',
            'created_at': datetime.now(),
            'reminder_sent': False
        }

        # Сохраняем данные пользователя для отзывов
        if user_id not in self.user_data:
            self.user_data[user_id] = {'name': name, 'phone': phone}

        self.appointment_id_counter += 1
        return appointment_id

    def get_appointment(self, appointment_id: int):
        return self.appointments.get(appointment_id)

    def update_appointment_status(self, appointment_id: int, status: str):
        if appointment_id in self.appointments:
            self.appointments[appointment_id]['status'] = status
            if status == 'completed':
                client_id = self.appointments[appointment_id]['user_id']
                self.clients.add(client_id)
            return True
        return False

    def add_review(self, user_id: int, text: str, rating: int) -> bool:
        if user_id in self.clients:
            user_info = self.user_data.get(user_id, {})
            self.reviews.append({
                'user_id': user_id,
                'user_name': user_info.get('name', 'Аноним'),
                'text': text,
                'rating': rating,
                'date': datetime.now()
            })
            return True
        return False

    def get_reviews(self, limit: int = 10):
        return self.reviews[-limit:] if self.reviews else []

    def get_user_appointments(self, user_id: int):
        return [app for app in self.appointments.values() if app['user_id'] == user_id]

    def get_pending_appointments(self):
        return [app for app in self.appointments.values() if app['status'] == 'pending']

    def get_upcoming_appointments_for_reminder(self):
        now = datetime.now()
        reminders = []

        for app in self.appointments.values():
            if app['status'] == 'approved' and not app['reminder_sent']:
                try:
                    app_time = datetime.strptime(app['date'], "%d.%m.%Y %H:%M")
                    if now < app_time <= now + timedelta(hours=4):
                        reminders.append(app)
                except ValueError:
                    continue
        return reminders

    def mark_reminder_sent(self, appointment_id: int):
        if appointment_id in self.appointments:
            self.appointments[appointment_id]['reminder_sent'] = True
            return True
        return False

# Инициализация базы данных
db = Database()

# Инициализация планировщика
scheduler = AsyncIOScheduler()

# Клавиатуры
def get_main_keyboard():
    keyboard = [
        [KeyboardButton("📝 Записаться на услугу"), KeyboardButton("💅 Наши услуги")],
        [KeyboardButton("⭐ Оставить отзыв"), KeyboardButton("📋 Посмотреть отзывы")],
        [KeyboardButton("📅 Мои записи"), KeyboardButton("ℹ️ Помощь")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_services_keyboard():
    keyboard = []
    for service_type, info in PRICES.items():
        keyboard.append([InlineKeyboardButton(
            f"{info['emoji']} {info['name']} - {info['price']}₽",
            callback_data=f'service_{service_type}'
        )])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')])
    return InlineKeyboardMarkup(keyboard)

def get_confirm_keyboard(appointment_id: int):
    keyboard = [
        [
            InlineKeyboardButton("✅ Одобрить", callback_data=f'approve_{appointment_id}'),
            InlineKeyboardButton("❌ Отклонить", callback_data=f'reject_{appointment_id}')
        ],
        [InlineKeyboardButton("👀 Подробности", callback_data=f'details_{appointment_id}')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_rating_keyboard():
    keyboard = []
    for i in range(1, 6):
        keyboard.append([InlineKeyboardButton("⭐" * i, callback_data=f'rating_{i}')])
    keyboard.append([InlineKeyboardButton("🔙 Отмена", callback_data='cancel_review')])
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])

# Команды бота
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = f"""
✨✨✨ Добро пожаловать в {BOT_NAME}! ✨✨✨

💖 *Ваш идеальный маникюр и педикюр начинаются здесь!* 💖

🌟 *Что я умею:*
📝 Записаться на услугу
💅 Показать услуги и цены
⭐ Оставить отзыв (только для клиентов)
📋 Посмотреть отзывы других
📅 Управлять своими записями

🎉 *Давайте создадим вашу идеальную красоту вместе!* 🎉
    """

    await update.message.reply_text(
        welcome_text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=get_main_keyboard()
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = f"""
📋 *Помощь по использованию {BOT_NAME}* 📋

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
- Вы получите уведомление за 4 часа до записи
- Модераторы уведомляют о подтверждении/отказе

📞 *Контакты:*
По всем вопросам обращайтесь к нашему администратору!
    """

    await update.message.reply_text(
        help_text,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать услуги и цены"""
    await update.message.reply_text(
        "💎 *Наши волшебные услуги:* 💎\n\n"
        "Выберите услугу для записи:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=get_services_keyboard()
    )

# Conversation Handler функции
async def start_appointment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать процесс записи"""
    await update.message.reply_text(
        "✨ *Давайте создадим вашу идеальную запись!* ✨\n\n"
        "Пожалуйста, выберите услугу:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=get_services_keyboard()
    )
    return CHOOSING_SERVICE

async def service_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора услуги"""
    query = update.callback_query
    await query.answer()

    if query.data.startswith('service_'):
        service_type = query.data.split('_')[1]
        context.user_data['service_type'] = service_type
        service_info = PRICES[service_type]

        await query.edit_message_text(
            f"Вы выбрали: *{service_info['name']}*\n\n"
            "📅 *Введите желаемую дату и время в формате:*\n"
            "*ДД.ММ.ГГГГ ЧЧ:ММ*\n"
            "Например: 25.12.2024 14:30\n\n"
            "⏰ *Время работы:* с 9:00 до 21:00",
            parse_mode=ParseMode.MARKDOWN
        )
        return ENTERING_DATE

    elif query.data == 'back_to_main':
        await query.edit_message_text("Возвращаемся в главное меню!")
        return ConversationHandler.END

async def date_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода даты"""
    text = update.message.text

    try:
        # Проверяем формат даты
        appointment_date = datetime.strptime(text, "%d.%m.%Y %H:%M")

        # Проверяем, что дата не в прошлом
        if appointment_date < datetime.now():
            await update.message.reply_text(
                "❌ Нельзя выбрать прошедшую дату!\n"
                "Пожалуйста, введите будущую дату и время:"
            )
            return ENTERING_DATE

        # Проверяем время работы (9:00-21:00)
        hour = appointment_date.hour
        if hour < 9 or hour >= 21:
            await update.message.reply_text(
                "❌ Мы работаем с 9:00 до 21:00!\n"
                "Пожалуйста, выберите время в рабочее время:"
            )
            return ENTERING_DATE

        context.user_data['date'] = text
        await update.message.reply_text(
            "📝 *Отлично!* 📝\n\n"
            "Теперь введите ваше имя:",
            parse_mode=ParseMode.MARKDOWN
        )
        return ENTERING_NAME

    except ValueError:
        await update.message.reply_text(
            "❌ Неправильный формат даты!\n"
            "Введите дату в формате: *ДД.ММ.ГГГГ ЧЧ:ММ*\n"
            "Например: 25.12.2024 14:30",
            parse_mode=ParseMode.MARKDOWN
        )
        return ENTERING_DATE

async def name_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода имени"""
    name = update.message.text.strip()

    if len(name) < 2:
        await update.message.reply_text("Пожалуйста, введите ваше настоящее имя:")
        return ENTERING_NAME

    context.user_data['name'] = name
    await update.message.reply_text(
        "📞 *Супер!* 📞\n\n"
        "Теперь введите ваш номер телефона:",
        parse_mode=ParseMode.MARKDOWN
    )
    return ENTERING_PHONE

async def phone_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода телефона"""
    phone = update.message.text.strip()

    if len(phone) < 5:
        await update.message.reply_text("Пожалуйста, введите корректный номер телефона:")
        return ENTERING_PHONE

    context.user_data['phone'] = phone
    await update.message.reply_text(
        "💭 *Последний шаг!* 💭\n\n"
        "Напишите комментарий или пожелания\n"
        "(или отправьте '-' если комментариев нет):",
        parse_mode=ParseMode.MARKDOWN
    )
    return ENTERING_COMMENT

async def comment_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода комментария и завершение записи"""
    comment = update.message.text
    if comment == '-':
        comment = 'Без комментария'

    # Получаем данные из context
    user_data = context.user_data
    user_id = update.effective_user.id

    # Создаем запись в базе данных
    appointment_id = db.add_appointment(
        user_id=user_id,
        service_type=user_data['service_type'],
        date_str=user_data['date'],
        name=user_data['name'],
        phone=user_data['phone'],
        comment=comment
    )

    # Получаем информацию об услуге
    service_info = PRICES[user_data['service_type']]

    # Отправляем подтверждение пользователю
    await update.message.reply_text(
        f"🎉 *Заявка создана!* 🎉\n\n"
        f"Ваша заявка #{appointment_id} отправлена на модерацию.\n"
        f"Ожидайте подтверждения в течение 24 часов.\n\n"
        f"📋 *Детали записи:*\n"
        f"💅 Услуга: {service_info['name']}\n"
        f"💰 Цена: {service_info['price']}₽\n"
        f"📅 Дата: {user_data['date']}\n"
        f"👤 Имя: {user_data['name']}\n"
        f"📞 Телефон: {user_data['phone']}\n"
        f"💬 Комментарий: {comment}\n\n"
        f"💖 Спасибо за выбор {BOT_NAME}! 💖",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=get_main_keyboard()
    )

    # Отправляем уведомление всем модераторам
    for moderator_id in MODERATOR_IDS:
        try:
            await context.bot.send_message(
                chat_id=moderator_id,
                text=f"🔔 *Новая заявка на запись!* 🔔\n\n"
                     f"📝 ID: #{appointment_id}\n"
                     f"👤 Имя: {user_data['name']}\n"
                     f"📞 Телефон: {user_data['phone']}\n"
                     f"💅 Услуга: {service_info['name']}\n"
                     f"💰 Цена: {service_info['price']}₽\n"
                     f"📅 Дата: {user_data['date']}\n"
                     f"💬 Комментарий: {comment}",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_confirm_keyboard(appointment_id)
            )
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление модератору {moderator_id}: {e}")

    # Очищаем временные данные
    context.user_data.clear()
    return ConversationHandler.END

async def cancel_appointment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена записи"""
    await update.message.reply_text(
        "Запись отменена.",
        reply_markup=get_main_keyboard()
    )
    context.user_data.clear()
    return ConversationHandler.END

# Обработка кнопок
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка inline кнопок"""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith('approve_'):
        appointment_id = int(data.split('_')[1])
        appointment = db.get_appointment(appointment_id)

        if appointment and db.update_appointment_status(appointment_id, 'approved'):
            # Уведомляем клиента
            try:
                await context.bot.send_message(
                    chat_id=appointment['user_id'],
                    text=f"🎉 *Отличные новости!* 🎉\n\n"
                         f"Ваша запись на *{appointment['service_name']}* подтверждена!\n"
                         f"📅 Дата: {appointment['date']}\n"
                         f"📝 Номер заявки: #{appointment_id}\n\n"
                         f"💖 Ждем вас в назначенное время! 💖",
                    parse_mode=ParseMode.MARKDOWN
                )
            except Exception as e:
                logger.error(f"Не удалось уведомить клиента: {e}")

            # Планируем напоминание
            try:
                app_time = datetime.strptime(appointment['date'], "%d.%m.%Y %H:%M")
                reminder_time = app_time - timedelta(hours=4)

                if reminder_time > datetime.now():
                    scheduler.add_job(
                        send_reminder,
                        trigger=DateTrigger(reminder_time),
                        args=[context.bot, appointment['user_id'], appointment_id,
                              appointment['service_name'], appointment['date']],
                        id=f"reminder_{appointment_id}"
                    )
            except Exception as e:
                logger.error(f"Ошибка планирования напоминания: {e}")

            await query.edit_message_text(
                f"✅ Запись #{appointment_id} одобрена!\n"
                f"Клиент уведомлен.",
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            await query.edit_message_text("❌ Запись не найдена!")

    elif data.startswith('reject_'):
        appointment_id = int(data.split('_')[1])
        appointment = db.get_appointment(appointment_id)

        if appointment and db.update_appointment_status(appointment_id, 'rejected'):
            try:
                await context.bot.send_message(
                    chat_id=appointment['user_id'],
                    text=f"😔 *Уведомление о записи* 😔\n\n"
                         f"К сожалению, ваша запись на *{appointment['service_name']}* отклонена.\n"
                         f"📅 Дата: {appointment['date']}\n"
                         f"📝 Номер заявки: #{appointment_id}\n\n"
                         f"Пожалуйста, выберите другое время или свяжитесь с администратором.",
                    parse_mode=ParseMode.MARKDOWN
                )
            except Exception as e:
                logger.error(f"Не удалось уведомить клиента: {e}")

            await query.edit_message_text(
                f"❌ Запись #{appointment_id} отклонена!\n"
                f"Клиент уведомлен.",
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            await query.edit_message_text("❌ Запись не найдена!")

    elif data.startswith('details_'):
        appointment_id = int(data.split('_')[1])
        appointment = db.get_appointment(appointment_id)

        if appointment:
            status_emoji = {
                'pending': '⏳',
                'approved': '✅',
                'rejected': '❌',
                'completed': '🎉'
            }.get(appointment['status'], '❓')

            details = f"""
📋 *Детали записи #{appointment_id}:*

{status_emoji} *Статус:* {appointment['status']}
👤 *Клиент:* {appointment['name']}
📞 *Телефон:* {appointment['phone']}
💅 *Услуга:* {appointment['service_name']}
📅 *Дата:* {appointment['date']}
💬 *Комментарий:* {appointment['comment']}
📅 *Создана:* {appointment['created_at'].strftime('%d.%m.%Y %H:%M')}
            """

            await query.edit_message_text(
                details,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_confirm_keyboard(appointment_id)
            )
        else:
            await query.edit_message_text("❌ Запись не найдена!")

    elif data.startswith('rating_'):
        rating = int(data.split('_')[1])
        context.user_data['review_rating'] = rating

        await query.edit_message_text(
            f"Вы выбрали рейтинг: {'⭐' * rating}\n\n"
            "📝 Теперь напишите ваш отзыв (максимум 500 символов):",
            parse_mode=ParseMode.MARKDOWN
        )
        context.user_data['review_step'] = True

    elif data == 'cancel_review':
        await query.edit_message_text("Создание отзыва отменено.")
        context.user_data.clear()

    elif data == 'back_to_main':
        await query.edit_message_text("Возвращаемся в главное меню!")
        context.user_data.clear()

# Обработка обычных сообщений
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстовых сообщений"""
    user_id = update.effective_user.id
    text = update.message.text

    # Обработка отзыва
    if context.user_data.get('review_step'):
        if len(text) > 500:
            await update.message.reply_text("❌ Слишком длинный отзыв! Максимум 500 символов:")
            return

        rating = context.user_data.get('review_rating', 5)

        if db.add_review(user_id, text, rating):
            await update.message.reply_text(
                "🎉 *Спасибо за ваш отзыв!* 🎉\n\n"
                "Ваш отзыв добавлен и будет виден другим пользователям.\n"
                "Мы ценим ваше мнение! 💖",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_main_keyboard()
            )
        else:
            await update.message.reply_text(
                "❌ Вы не можете оставить отзыв, так как еще не посещали наши процедуры.\n"
                "После первого визита вы сможете поделиться впечатлениями!",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_main_keyboard()
            )

        context.user_data.clear()
        return

    # Обработка команд из главного меню
    if text == "📝 Записаться на услугу":
        await start_appointment(update, context)
        return CHOOSING_SERVICE

    elif text == "💅 Наши услуги":
        await show_services(update, context)

    elif text == "⭐ Оставить отзыв":
        if user_id in db.clients:
            context.user_data['review_step'] = True
            await update.message.reply_text(
                "✨ *Оставьте свой отзыв!* ✨\n\n"
                "Пожалуйста, выберите оценку от 1 до 5 звезд:",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_rating_keyboard()
            )
        else:
            await update.message.reply_text(
                "😔 *Извините!* 😔\n\n"
                "Оставлять отзывы могут только клиенты, "
                "которые уже посетили наши процедуры.\n\n"
                "💅 Запишитесь к нам и станьте частью нашей красивой семьи!",
                parse_mode=ParseMode.MARKDOWN
            )

    elif text == "📋 Посмотреть отзывы":
        reviews = db.get_reviews(limit=10)

        if reviews:
            reviews_text = "✨ *Отзывы наших клиентов:* ✨\n\n"
            for i, review in enumerate(reviews, 1):
                reviews_text += f"{i}. {'⭐' * review['rating']}\n"
                reviews_text += f"   {review['text']}\n"
                reviews_text += f"   👤 {review['user_name']}\n"
                reviews_text += f"   📅 {review['date'].strftime('%d.%m.%Y %H:%M')}\n\n"

            await update.message.reply_text(
                reviews_text,
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            await update.message.reply_text(
                "😊 Пока нет отзывов. Будьте первым!",
                parse_mode=ParseMode.MARKDOWN
            )

    elif text == "📅 Мои записи":
        appointments = db.get_user_appointments(user_id)

        if appointments:
            appointments_text = "📋 *Ваши записи:* 📋\n\n"
            for app in sorted(appointments, key=lambda x: x['created_at'], reverse=True):
                status_emoji = {
                    'pending': '⏳ Ожидание',
                    'approved': '✅ Подтверждена',
                    'rejected': '❌ Отклонена',
                    'completed': '🎉 Завершена'
                }.get(app['status'], '❓ Неизвестно')

                appointments_text += (
                    f"📝 *Запись #{app['id']}*\n"
                    f"💅 {app['service_name']}\n"
                    f"📅 {app['date']}\n"
                    f"🔰 {status_emoji}\n"
                    f"📞 {app['phone']}\n"
                    f"💬 {app['comment']}\n\n"
                )

            await update.message.reply_text(
                appointments_text,
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            await update.message.reply_text(
                "📭 У вас пока нет записей.\n"
                "Нажмите '📝 Записаться на услугу' для первой записи!",
                parse_mode=ParseMode.MARKDOWN
            )

    elif text == "ℹ️ Помощь":
        await help_command(update, context)

# Функции уведомлений
async def send_reminder(bot, user_id, appointment_id, service_name, appointment_date):
    """Отправить напоминание за 4 часа до записи"""
    try:
        # Проверяем, не отправлено ли уже напоминание
        appointment = db.get_appointment(appointment_id)
        if appointment and not appointment.get('reminder_sent', False):
            await bot.send_message(
                chat_id=user_id,
                text=f"⏰ *Напоминание о записи!* ⏰\n\n"
                     f"Через 4 часа у вас запись на *{service_name}*\n"
                     f"📅 Дата: {appointment_date}\n"
                     f"📝 Номер заявки: #{appointment_id}\n\n"
                     f"💖 Не опаздывайте! Ждем вас! 💖",
                parse_mode=ParseMode.MARKDOWN
            )
            db.mark_reminder_sent(appointment_id)
    except Exception as e:
        logger.error(f"Ошибка отправки напоминания: {e}")

async def check_reminders():
    """Периодическая проверка напоминаний"""
    while True:
        try:
            appointments_for_reminder = db.get_upcoming_appointments_for_reminder()

            for appointment in appointments_for_reminder:
                try:
                    app_time = datetime.strptime(appointment['date'], "%d.%m.%Y %H:%M")
                    reminder_time = app_time - timedelta(hours=4)

                    if datetime.now() >= reminder_time:
                        # Отправляем немедленно
                        from main import application
                        bot = application.bot

                        await send_reminder(
                            bot,
                            appointment['user_id'],
                            appointment['id'],
                            appointment['service_name'],
                            appointment['date']
                        )
                except Exception as e:
                    logger.error(f"Ошибка обработки напоминания: {e}")

            # Проверяем каждую минуту
            await asyncio.sleep(60)

        except Exception as e:
            logger.error(f"Ошибка в check_reminders: {e}")
            await asyncio.sleep(60)

async def on_startup(application: Application):
    """Действия при запуске бота"""
    logger.info("Бот запущен!")

    # Запускаем фоновую задачу проверки напоминаний
    asyncio.create_task(check_reminders())

    # Отправляем уведомление модераторам
    for moderator_id in MODERATOR_IDS:
        try:
            await application.bot.send_message(
                chat_id=moderator_id,
                text=f"🤖 *{BOT_NAME} запущен и готов к работе!* 🤖\n\n"
                     f"Бот успешно запущен в {datetime.now().strftime('%d.%m.%Y %H:%M')}\n"
                     f"Ожидаю новые заявки...",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.error(f"Не удалось уведомить модератора {moderator_id}: {e}")

async def on_shutdown(application: Application):
    """Действия при остановке бота"""
    logger.info("Бот остановлен!")

    # Останавливаем планировщик
    scheduler.shutdown()

def main():
    """Основная функция запуска бота"""
    # Проверяем токен
    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN не найден в .env файле!")
        return

    if not MODERATOR_IDS:
        logger.warning("⚠️ MODERATOR_IDS не указаны в .env файле!")

    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).post_init(on_startup).post_shutdown(on_shutdown).build()

    # Создаем ConversationHandler для записи
    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^📝 Записаться на услугу$"), start_appointment)],
        states={
            CHOOSING_SERVICE: [CallbackQueryHandler(service_chosen, pattern='^(service_|back_to_main)')],
            ENTERING_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, date_received)],
            ENTERING_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name_received)],
            ENTERING_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, phone_received)],
            ENTERING_COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, comment_received)],
        },
        fallbacks=[MessageHandler(filters.Regex("^❌ Отмена$"), cancel_appointment)],
    )

    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Запускаем планировщик
    scheduler.start()

    # Запускаем бота
    logger.info(f"✨ {BOT_NAME} запущен и готов к работе! ✨")
    logger.info(f"🤖 Токен: {BOT_TOKEN[:10]}...")
    logger.info(f"👮 Модераторы: {MODERATOR_IDS}")

    # Запускаем polling
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True
    )

if __name__ == '__main__':
    main()
