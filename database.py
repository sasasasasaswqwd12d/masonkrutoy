import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)

@dataclass
class Appointment:
    """Модель записи на услугу"""
    id: int = None
    user_id: int = None
    username: str = None
    first_name: str = None
    last_name: str = None
    service_type: str = None  # manicure, pedicure, combo
    service_name: str = None
    appointment_date: datetime = None
    client_name: str = None
    phone: str = None
    comment: str = None
    status: str = 'pending'  # pending, approved, rejected, completed, cancelled
    created_at: datetime = None
    updated_at: datetime = None
    reminder_sent: bool = False

    def to_dict(self) -> Dict:
        """Конвертация в словарь"""
        result = asdict(self)
        # Конвертируем datetime в строку
        for key in ['appointment_date', 'created_at', 'updated_at']:
            if result[key]:
                result[key] = result[key].isoformat()
        return result

    @classmethod
    def from_dict(cls, data: Dict) -> 'Appointment':
        """Создание из словаря"""
        # Конвертируем строки в datetime
        for key in ['appointment_date', 'created_at', 'updated_at']:
            if key in data and data[key]:
                try:
                    data[key] = datetime.fromisoformat(data[key])
                except (ValueError, TypeError):
                    data[key] = None
        return cls(**data)

@dataclass
class Review:
    """Модель отзыва"""
    id: int = None
    user_id: int = None
    username: str = None
    client_name: str = None
    rating: int = None  # 1-5
    text: str = None
    is_verified: bool = True  # Отзыв от реального клиента
    created_at: datetime = None

    def to_dict(self) -> Dict:
        """Конвертация в словарь"""
        result = asdict(self)
        if result['created_at']:
            result['created_at'] = result['created_at'].isoformat()
        return result

class Database:
    """Класс для работы с базой данных SQLite"""

    def __init__(self, db_path: str = 'beauty_bot.db'):
        self.db_path = db_path
        self.init_db()

    def init_db(self):
        """Инициализация базы данных"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Таблица записей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    service_type TEXT NOT NULL,
                    service_name TEXT NOT NULL,
                    appointment_date TEXT NOT NULL,
                    client_name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    comment TEXT,
                    status TEXT DEFAULT 'pending',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    reminder_sent INTEGER DEFAULT 0
                )
            ''')

            # Таблица отзывов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    client_name TEXT,
                    rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
                    text TEXT NOT NULL,
                    is_verified INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES appointments(user_id)
                )
            ''')

            # Таблица клиентов (те, кто уже посетил процедуры)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS verified_clients (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    last_visit TEXT,
                    total_visits INTEGER DEFAULT 1
                )
            ''')

            # Индексы для быстрого поиска
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_appointments_user_id
                ON appointments(user_id)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_appointments_status
                ON appointments(status)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_appointments_date
                ON appointments(appointment_date)
            ''')

            conn.commit()

    def _get_connection(self) -> sqlite3.Connection:
        """Получить соединение с БД"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # Методы для работы с записями
    def add_appointment(self, appointment: Appointment) -> int:
        """Добавить новую запись"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            appointment.created_at = datetime.now()
            appointment.updated_at = datetime.now()

            cursor.execute('''
                INSERT INTO appointments
                (user_id, username, first_name, last_name, service_type, service_name,
                 appointment_date, client_name, phone, comment, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                appointment.user_id,
                appointment.username,
                appointment.first_name,
                appointment.last_name,
                appointment.service_type,
                appointment.service_name,
                appointment.appointment_date.isoformat() if appointment.appointment_date else None,
                appointment.client_name,
                appointment.phone,
                appointment.comment,
                appointment.status,
                appointment.created_at.isoformat(),
                appointment.updated_at.isoformat()
            ))

            appointment_id = cursor.lastrowid
            conn.commit()
            return appointment_id

    def get_appointment(self, appointment_id: int) -> Optional[Appointment]:
        """Получить запись по ID"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM appointments WHERE id = ?', (appointment_id,))
            row = cursor.fetchone()

            if row:
                return self._row_to_appointment(row)
            return None

    def update_appointment_status(self, appointment_id: int, status: str) -> bool:
        """Обновить статус записи"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE appointments
                SET status = ?, updated_at = ?
                WHERE id = ?
            ''', (status, datetime.now().isoformat(), appointment_id))

            conn.commit()
            return cursor.rowcount > 0

    def mark_reminder_sent(self, appointment_id: int) -> bool:
        """Пометить, что напоминание отправлено"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE appointments
                SET reminder_sent = 1, updated_at = ?
                WHERE id = ?
            ''', (datetime.now().isoformat(), appointment_id))

            conn.commit()
            return cursor.rowcount > 0

    def get_user_appointments(self, user_id: int, limit: int = 10) -> List[Appointment]:
        """Получить записи пользователя"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM appointments
                WHERE user_id = ?
                ORDER BY appointment_date DESC
                LIMIT ?
            ''', (user_id, limit))

            return [self._row_to_appointment(row) for row in cursor.fetchall()]

    def get_pending_appointments(self) -> List[Appointment]:
        """Получить все ожидающие записи"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM appointments
                WHERE status = 'pending'
                ORDER BY created_at DESC
            ''')

            return [self._row_to_appointment(row) for row in cursor.fetchall()]

    def get_appointments_for_reminder(self, hours_before: int) -> List[Appointment]:
        """Получить записи, для которых нужно отправить напоминание"""
        reminder_time = datetime.now() + timedelta(hours=hours_before)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM appointments
                WHERE status = 'approved'
                AND reminder_sent = 0
                AND datetime(appointment_date) BETWEEN datetime(?) AND datetime(?, '+1 hour')
            ''', (
                reminder_time.isoformat(),
                reminder_time.isoformat()
            ))

            return [self._row_to_appointment(row) for row in cursor.fetchall()]

    def _row_to_appointment(self, row) -> Appointment:
        """Конвертировать строку БД в объект Appointment"""
        appointment = Appointment(
            id=row['id'],
            user_id=row['user_id'],
            username=row['username'],
            first_name=row['first_name'],
            last_name=row['last_name'],
            service_type=row['service_type'],
            service_name=row['service_name'],
            client_name=row['client_name'],
            phone=row['phone'],
            comment=row['comment'],
            status=row['status'],
            reminder_sent=bool(row['reminder_sent'])
        )

        # Конвертируем даты
        for date_field in ['appointment_date', 'created_at', 'updated_at']:
            if row[date_field]:
                try:
                    setattr(appointment, date_field, datetime.fromisoformat(row[date_field]))
                except ValueError:
                    setattr(appointment, date_field, None)

        return appointment

    # Методы для работы с отзывами
    def add_review(self, review: Review) -> int:
        """Добавить отзыв"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            review.created_at = datetime.now()

            cursor.execute('''
                INSERT INTO reviews
                (user_id, username, client_name, rating, text, is_verified, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                review.user_id,
                review.username,
                review.client_name,
                review.rating,
                review.text,
                1 if review.is_verified else 0,
                review.created_at.isoformat()
            ))

            review_id = cursor.lastrowid
            conn.commit()
            return review_id

    def get_reviews(self, limit: int = 20, offset: int = 0) -> List[Review]:
        """Получить отзывы"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM reviews
                WHERE is_verified = 1
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            ''', (limit, offset))

            return [self._row_to_review(row) for row in cursor.fetchall()]

    def get_user_reviews(self, user_id: int) -> List[Review]:
        """Получить отзывы пользователя"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM reviews
                WHERE user_id = ?
                ORDER BY created_at DESC
            ''', (user_id,))

            return [self._row_to_review(row) for row in cursor.fetchall()]

    def can_user_review(self, user_id: int) -> bool:
        """Может ли пользователь оставлять отзыв (был ли на процедурах)"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT COUNT(*) as count FROM appointments
                WHERE user_id = ? AND status = 'completed'
            ''', (user_id,))

            result = cursor.fetchone()
            return result['count'] > 0

    def _row_to_review(self, row) -> Review:
        """Конвертировать строку БД в объект Review"""
        review = Review(
            id=row['id'],
            user_id=row['user_id'],
            username=row['username'],
            client_name=row['client_name'],
            rating=row['rating'],
            text=row['text'],
            is_verified=bool(row['is_verified'])
        )

        if row['created_at']:
            try:
                review.created_at = datetime.fromisoformat(row['created_at'])
            except ValueError:
                review.created_at = None

        return review

    # Методы для работы с верифицированными клиентами
    def add_verified_client(self, user_id: int, username: str = None,
                           first_name: str = None, last_name: str = None):
        """Добавить верифицированного клиента"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Проверяем, существует ли уже клиент
            cursor.execute('SELECT * FROM verified_clients WHERE user_id = ?', (user_id,))
            existing = cursor.fetchone()

            if existing:
                # Обновляем количество посещений
                cursor.execute('''
                    UPDATE verified_clients
                    SET total_visits = total_visits + 1,
                        last_visit = ?,
                        username = COALESCE(?, username),
                        first_name = COALESCE(?, first_name),
                        last_name = COALESCE(?, last_name)
                    WHERE user_id = ?
                ''', (
                    datetime.now().isoformat(),
                    username, first_name, last_name,
                    user_id
                ))
            else:
                # Добавляем нового клиента
                cursor.execute('''
                    INSERT INTO verified_clients
                    (user_id, username, first_name, last_name, last_visit, total_visits)
                    VALUES (?, ?, ?, ?, ?, 1)
                ''', (
                    user_id,
                    username,
                    first_name,
                    last_name,
                    datetime.now().isoformat()
                ))

            conn.commit()

    def is_verified_client(self, user_id: int) -> bool:
        """Является ли пользователь верифицированным клиентом"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM verified_clients WHERE user_id = ?', (user_id,))
            return cursor.fetchone() is not None

    # Статистика
    def get_statistics(self) -> Dict[str, Any]:
        """Получить статистику"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            # Общее количество записей
            cursor.execute('SELECT COUNT(*) as count FROM appointments')
            stats['total_appointments'] = cursor.fetchone()['count']

            # Записи по статусам
            cursor.execute('''
                SELECT status, COUNT(*) as count
                FROM appointments
                GROUP BY status
            ''')
            stats['appointments_by_status'] = dict(cursor.fetchall())

            # Количество отзывов
            cursor.execute('SELECT COUNT(*) as count FROM reviews WHERE is_verified = 1')
            stats['total_reviews'] = cursor.fetchone()['count']

            # Средний рейтинг
            cursor.execute('SELECT AVG(rating) as avg_rating FROM reviews WHERE is_verified = 1')
            stats['avg_rating'] = cursor.fetchone()['avg_rating'] or 0

            # Количество клиентов
            cursor.execute('SELECT COUNT(*) as count FROM verified_clients')
            stats['total_clients'] = cursor.fetchone()['count']

            return stats

# Синглтон экземпляр базы данных
db = Database()

__all__ = ['Appointment', 'Review', 'Database', 'db']
