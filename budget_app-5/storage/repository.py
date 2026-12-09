"""Абстрактное хранилище данных (<<abstract>>) и реализация SQLiteRepository."""

from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
import sqlite3
from typing import Any, List, Optional, Type

from models.entities import (
    Категория,
    ЛимитБюджета,
    Отчет,
    Пользователь,
    Транзакция,
    Уведомление,
)


class ХранилищеДанных(ABC):
    """<<abstract>> ХранилищеДанных из базовой диаграммы классов (Рис. 5)."""

    @abstractmethod
    def сохранить(self, объект: Any) -> Any:
        """Сохранить объект в хранилище."""

    @abstractmethod
    def загрузить(self, id: int, тип_объекта: Optional[Type] = None) -> Optional[Any]:
        """Загрузить объект по идентификатору."""

    @abstractmethod
    def удалить(self, id: int, тип_объекта: Optional[Type] = None) -> bool:
        """Удалить объект по идентификатору."""

    # Расширение: на диаграмме классов нет метода выборки списка объектов
    @abstractmethod
    def загрузить_все(self, тип_объекта: Type) -> List[Any]:
        """Загрузить все объекты указанного класса."""


class SQLiteRepository(ХранилищеДанных):
    """Конкретная реализация ХранилищеДанных на базе SQLite3 (рекомендации Этапа 5)."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.db_path = db_path
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                user_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount TEXT NOT NULL,
                tx_date TEXT NOT NULL,
                type TEXT NOT NULL,
                comment TEXT,
                category TEXT,
                user_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS budget_limits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount TEXT NOT NULL,
                period TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                category TEXT,
                user_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                notif_date TEXT NOT NULL,
                type TEXT NOT NULL,
                is_read INTEGER NOT NULL,
                user_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount TEXT NOT NULL,
                period TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                type TEXT NOT NULL,
                user_id INTEGER
            );
            """
        )
        self._conn.commit()

    def сохранить(self, объект: Any) -> Any:
        cur = self._conn.cursor()
        if isinstance(объект, Пользователь):
            if объект.id and self.загрузить(объект.id, Пользователь):
                cur.execute(
                    "UPDATE users SET name=?, email=?, password=? WHERE id=?",
                    (объект.имя, объект.email, объект.пароль, объект.id),
                )
            else:
                cur.execute(
                    "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                    (объект.имя, объект.email, объект.пароль),
                )
                объект.id = cur.lastrowid
        elif isinstance(объект, Категория):
            if объект.id and self.загрузить(объект.id, Категория):
                cur.execute(
                    "UPDATE categories SET name=?, type=?, user_id=? WHERE id=?",
                    (объект.название, объект.тип, объект.пользователь_id, объект.id),
                )
            else:
                cur.execute(
                    "INSERT INTO categories (name, type, user_id) VALUES (?, ?, ?)",
                    (объект.название, объект.тип, объект.пользователь_id),
                )
                объект.id = cur.lastrowid
        elif isinstance(объект, Транзакция):
            if объект.id and self.загрузить(объект.id, Транзакция):
                cur.execute(
                    """UPDATE transactions
                       SET amount=?, tx_date=?, type=?, comment=?, category=?, user_id=?
                       WHERE id=?""",
                    (
                        str(объект.сумма),
                        объект.дата.isoformat(),
                        объект.тип,
                        объект.комментарий,
                        объект.категория,
                        объект.пользователь_id,
                        объект.id,
                    ),
                )
            else:
                cur.execute(
                    """INSERT INTO transactions
                       (amount, tx_date, type, comment, category, user_id)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        str(объект.сумма),
                        объект.дата.isoformat(),
                        объект.тип,
                        объект.комментарий,
                        объект.категория,
                        объект.пользователь_id,
                    ),
                )
                объект.id = cur.lastrowid
        elif isinstance(объект, ЛимитБюджета):
            if объект.id and self.загрузить(объект.id, ЛимитБюджета):
                cur.execute(
                    """UPDATE budget_limits
                       SET amount=?, period=?, start_date=?, end_date=?, category=?, user_id=?
                       WHERE id=?""",
                    (
                        str(объект.сумма),
                        объект.период,
                        объект.датаНачала.isoformat(),
                        объект.датаОкончания.isoformat(),
                        объект.категория,
                        объект.пользователь_id,
                        объект.id,
                    ),
                )
            else:
                cur.execute(
                    """INSERT INTO budget_limits
                       (amount, period, start_date, end_date, category, user_id)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        str(объект.сумма),
                        объект.период,
                        объект.датаНачала.isoformat(),
                        объект.датаОкончания.isoformat(),
                        объект.категория,
                        объект.пользователь_id,
                    ),
                )
                объект.id = cur.lastrowid
        elif isinstance(объект, Уведомление):
            if объект.id and self.загрузить(объект.id, Уведомление):
                cur.execute(
                    """UPDATE notifications
                       SET text=?, notif_date=?, type=?, is_read=?, user_id=?
                       WHERE id=?""",
                    (
                        объект.текст,
                        объект.дата.isoformat(),
                        объект.тип,
                        int(объект.прочитано),
                        объект.пользователь_id,
                        объект.id,
                    ),
                )
            else:
                cur.execute(
                    """INSERT INTO notifications
                       (text, notif_date, type, is_read, user_id)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        объект.текст,
                        объект.дата.isoformat(),
                        объект.тип,
                        int(объект.прочитано),
                        объект.пользователь_id,
                    ),
                )
                объект.id = cur.lastrowid
        elif isinstance(объект, Отчет):
            cur.execute(
                """INSERT INTO reports
                   (amount, period, start_date, end_date, type, user_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    str(объект.сумма),
                    объект.период,
                    объект.датаНачала.isoformat(),
                    объект.датаОкончания.isoformat(),
                    объект.тип,
                    объект.пользователь_id,
                ),
            )
            объект.id = cur.lastrowid
        else:
            raise TypeError(f"Неподдерживаемый тип объекта: {type(объект).__name__}")
        self._conn.commit()
        return объект

    def _row_to_obj(self, row: sqlite3.Row, тип_объекта: Type) -> Any:
        if тип_объекта is Пользователь:
            return Пользователь(
                id=row["id"], имя=row["name"], email=row["email"], пароль=row["password"]
            )
        if тип_объекта is Категория:
            return Категория(
                id=row["id"],
                название=row["name"],
                тип=row["type"],
                пользователь_id=row["user_id"],
            )
        if тип_объекта is Транзакция:
            return Транзакция(
                id=row["id"],
                сумма=Decimal(row["amount"]),
                дата=date.fromisoformat(row["tx_date"]),
                тип=row["type"],
                комментарий=row["comment"] or "",
                категория=row["category"] or "",
                пользователь_id=row["user_id"],
            )
        if тип_объекта is ЛимитБюджета:
            return ЛимитБюджета(
                id=row["id"],
                сумма=Decimal(row["amount"]),
                период=row["period"],
                датаНачала=date.fromisoformat(row["start_date"]),
                датаОкончания=date.fromisoformat(row["end_date"]),
                категория=row["category"] or "Общий",
                пользователь_id=row["user_id"],
            )
        if тип_объекта is Уведомление:
            return Уведомление(
                id=row["id"],
                текст=row["text"],
                дата=date.fromisoformat(row["notif_date"]),
                тип=row["type"],
                прочитано=bool(row["is_read"]),
                пользователь_id=row["user_id"],
            )
        if тип_объекта is Отчет:
            return Отчет(
                id=row["id"],
                сумма=Decimal(row["amount"]),
                период=row["period"],
                датаНачала=date.fromisoformat(row["start_date"]),
                датаОкончания=date.fromisoformat(row["end_date"]),
                тип=row["type"],
                пользователь_id=row["user_id"],
            )
        raise TypeError(f"Неизвестный тип: {тип_объекта}")

    _TABLES = {
        Пользователь: "users",
        Категория: "categories",
        Транзакция: "transactions",
        ЛимитБюджета: "budget_limits",
        Уведомление: "notifications",
        Отчет: "reports",
    }

    def загрузить(self, id: int, тип_объекта: Optional[Type] = None) -> Optional[Any]:
        target_type = тип_объекта or Транзакция
        table = self._TABLES[target_type]
        cur = self._conn.cursor()
        cur.execute(f"SELECT * FROM {table} WHERE id = ?", (id,))
        row = cur.fetchone()
        return self._row_to_obj(row, target_type) if row else None

    def удалить(self, id: int, тип_объекта: Optional[Type] = None) -> bool:
        target_type = тип_объекта or Транзакция
        table = self._TABLES[target_type]
        cur = self._conn.cursor()
        cur.execute(f"DELETE FROM {table} WHERE id = ?", (id,))
        self._conn.commit()
        return cur.rowcount > 0

    def загрузить_все(self, тип_объекта: Type) -> List[Any]:
        table = self._TABLES[тип_объекта]
        cur = self._conn.cursor()
        cur.execute(f"SELECT * FROM {table}")
        return [self._row_to_obj(r, тип_объекта) for r in cur.fetchall()]
