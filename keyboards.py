from typing import List, Optional
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)
from config import Config

class Keyboards:
    """Класс для создания клавиатур"""

    @staticmethod
    def get_main_keyboard() -> ReplyKeyboardMarkup:
        """Главная клавиатура меню"""
        keyboard = [
            [KeyboardButton("📝 Записаться на услугу"), KeyboardButton("💅 Наши услуги")],
            [KeyboardButton("⭐ Оставить отзыв"), KeyboardButton("📋 Посмотреть отзывы")],
            [KeyboardButton("📅 Мои записи"), KeyboardButton("ℹ️ Помощь")]
        ]

        # Добавляем админские кнопки для модераторов (в примере не используется, но можно расширить)
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    @staticmethod
    def get_remove_keyboard() -> ReplyKeyboardRemove:
        """Убрать клавиатуру"""
        return ReplyKeyboardRemove()

    @staticmethod
    def get_services_keyboard(back_button: bool = True) -> InlineKeyboardMarkup:
        """Клавиатура выбора услуг"""
        keyboard = []

        for service_type, service_info in Config.PRICES.items():
            button_text = f"{service_info['name']} - {service_info['price']}₽"
            keyboard.append([
                InlineKeyboardButton(button_text, callback_data=f'service_{service_type}')
            ])

        if back_button:
            keyboard.append([
                InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')
            ])

        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_confirm_keyboard(appointment_id: int, show_details: bool = True) -> InlineKeyboardMarkup:
        """Клавиатура для подтверждения/отклонения заявки (для модераторов)"""
        keyboard = [
            [
                InlineKeyboardButton("✅ Одобрить", callback_data=f'approve_{appointment_id}'),
                InlineKeyboardButton("❌ Отклонить", callback_data=f'reject_{appointment_id}')
            ]
        ]

        if show_details:
            keyboard.append([
                InlineKeyboardButton("👀 Посмотреть детали", callback_data=f'details_{appointment_id}')
            ])

        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_rating_keyboard() -> InlineKeyboardMarkup:
        """Клавиатура выбора рейтинга для отзыва"""
        keyboard = []

        # Кнопки с 1-5 звездами
        for i in range(1, 6):
            stars = "⭐" * i
            keyboard.append([
                InlineKeyboardButton(stars, callback_data=f'rating_{i}')
            ])

        # Кнопка отмены
        keyboard.append([
            InlineKeyboardButton("🔙 Отмена", callback_data='cancel_review')
        ])

        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_appointment_actions_keyboard(appointment_id: int, can_cancel: bool = True) -> InlineKeyboardMarkup:
        """Клавиатура действий с записью (для пользователя)"""
        keyboard = []

        if can_cancel:
            keyboard.append([
                InlineKeyboardButton("❌ Отменить запись", callback_data=f'cancel_app_{appointment_id}')
            ])

        keyboard.append([
            InlineKeyboardButton("👀 Детали записи", callback_data=f'view_app_{appointment_id}')
        ])

        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_reviews_navigation_keyboard(offset: int, total_reviews: int, reviews_per_page: int = 5) -> Optional[InlineKeyboardMarkup]:
        """Клавиатура навигации по отзывам"""
        if total_reviews <= reviews_per_page:
            return None

        keyboard = []
        buttons = []

        # Кнопка "Назад"
        if offset > 0:
            buttons.append(InlineKeyboardButton("◀️ Назад", callback_data=f'reviews_{max(0, offset - reviews_per_page)}'))

        # Кнопка "Вперед"
        if offset + reviews_per_page < total_reviews:
            buttons.append(InlineKeyboardButton("Вперед ▶️", callback_data=f'reviews_{offset + reviews_per_page}'))

        if buttons:
            keyboard.append(buttons)
            keyboard.append([
                InlineKeyboardButton("🔙 В главное меню", callback_data='back_to_main')
            ])
            return InlineKeyboardMarkup(keyboard)

        return None

    @staticmethod
    def get_admin_keyboard() -> ReplyKeyboardMarkup:
        """Админская клавиатура (для модераторов)"""
        keyboard = [
            [KeyboardButton("📋 Ожидающие заявки"), KeyboardButton("📊 Статистика")],
            [KeyboardButton("👥 Клиенты"), KeyboardButton("⭐ Модерация отзывов")],
            [KeyboardButton("🔙 В главное меню")]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    @staticmethod
    def get_yes_no_keyboard(callback_prefix: str, item_id: int) -> InlineKeyboardMarkup:
        """Клавиатура Да/Нет"""
        keyboard = [
            [
                InlineKeyboardButton("✅ Да", callback_data=f'{callback_prefix}_yes_{item_id}'),
                InlineKeyboardButton("❌ Нет", callback_data=f'{callback_prefix}_no_{item_id}')
            ]
        ]
        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_time_slots_keyboard(date_str: str, available_slots: List[str]) -> InlineKeyboardMarkup:
        """Клавиатура выбора времени"""
        keyboard = []

        # Группируем слоты по 2 в ряд
        for i in range(0, len(available_slots), 2):
            row = []
            row.append(InlineKeyboardButton(
                available_slots[i],
                callback_data=f'time_{date_str}_{available_slots[i]}'
            ))

            if i + 1 < len(available_slots):
                row.append(InlineKeyboardButton(
                    available_slots[i + 1],
                    callback_data=f'time_{date_str}_{available_slots[i + 1]}'
                ))

            keyboard.append(row)

        keyboard.append([
            InlineKeyboardButton("🔙 Выбрать другую дату", callback_data='choose_date')
        ])

        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_calendar_keyboard(year: int, month: int) -> InlineKeyboardMarkup:
        """Клавиатура календаря для выбора даты"""
        import calendar

        # Заголовок с месяцем и годом
        month_name = calendar.month_name[month]
        keyboard = [
            [InlineKeyboardButton(f"{month_name} {year}", callback_data='ignore')]
        ]

        # Дни недели
        weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
        keyboard.append([
            InlineKeyboardButton(day, callback_data='ignore') for day in weekdays
        ])

        # Дни месяца
        cal = calendar.monthcalendar(year, month)
        today = datetime.now().date()

        for week in cal:
            row = []
            for day in week:
                if day == 0:
                    # Пустая кнопка
                    row.append(InlineKeyboardButton(" ", callback_data='ignore'))
                else:
                    date_obj = datetime(year, month, day).date()

                    # Проверяем, не прошедшая ли это дата
                    if date_obj < today:
                        # Прошедшая дата - неактивная
                        row.append(InlineKeyboardButton(f"❌{day}", callback_data='ignore'))
                    else:
                        # Активная дата
                        date_str = date_obj.strftime("%Y-%m-%d")
                        row.append(InlineKeyboardButton(str(day), callback_data=f'date_{date_str}'))

            keyboard.append(row)

        # Навигация по месяцам
        nav_row = []
        if month == 1:
            prev_month = 12
            prev_year = year - 1
        else:
            prev_month = month - 1
            prev_year = year

        if month == 12:
            next_month = 1
            next_year = year + 1
        else:
            next_month = month + 1
            next_year = year

        nav_row.append(InlineKeyboardButton("◀️", callback_data=f'calendar_{prev_year}_{prev_month}'))
        nav_row.append(InlineKeyboardButton("Сегодня", callback_data=f'date_{today.strftime("%Y-%m-%d")}'))
        nav_row.append(InlineKeyboardButton("▶️", callback_data=f'calendar_{next_year}_{next_month}'))

        keyboard.append(nav_row)
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='back_to_services')])

        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def get_back_keyboard(back_to: str = 'main') -> InlineKeyboardMarkup:
        """Простая кнопка "Назад" """
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data=f'back_to_{back_to}')]]
        return InlineKeyboardMarkup(keyboard)

# Импорт для календаря
from datetime import datetime

__all__ = ['Keyboards']
