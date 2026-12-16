"""Логика сервиса записи на занятие (SQLite). Только учебные данные."""
import re
import sqlite3
from datetime import datetime, timezone


class BookingError(Exception):
    """Базовая ошибка домена."""


class ValidationError(BookingError):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


class SlotFull(BookingError):
    """Мест в слоте не осталось."""


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path):
    con = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    return con


DEFAULT_SLOTS = [
    ("Пробное занятие · пайка", "2026-12-20 11:00", 2),
    ("Пробное занятие · диагностика", "2026-12-20 13:00", 2),
    ("Пробное занятие · сборка", "2026-12-21 18:00", 2),
]


def init_db(con):
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS slots(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            datetime TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK (capacity > 0)
        );
        CREATE TABLE IF NOT EXISTS bookings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_id INTEGER NOT NULL REFERENCES slots(id),
            name TEXT NOT NULL,
            contact TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    count = con.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    if count == 0:
        con.executemany(
            "INSERT INTO slots(title, datetime, capacity) VALUES(?,?,?)",
            DEFAULT_SLOTS,
        )


# --- Проверки полей -------------------------------------------------------

def normalize_name(value):
    if not isinstance(value, str):
        raise ValidationError("Введите имя.", "name")
    name = value.strip()
    if not (2 <= len(name) <= 60):
        raise ValidationError("Имя: от 2 до 60 символов.", "name")
    return name


def normalize_contact(value):
    if not isinstance(value, str):
        raise ValidationError("Введите контакт.", "contact")
    contact = value.strip()
    if not (5 <= len(contact) <= 120):
        raise ValidationError("Контакт: от 5 до 120 символов.", "contact")
    has_at = bool(re.search(r"@", contact))
    digits = sum(ch.isdigit() for ch in contact)
    if not has_at and digits < 5:
        raise ValidationError("Контакт: укажите e-mail или телефон.", "contact")
    return contact


# --- Чтение и запись ------------------------------------------------------

def list_slots(con):
    rows = con.execute("SELECT id, title, datetime, capacity FROM slots ORDER BY id").fetchall()
    result = []
    for r in rows:
        taken = con.execute("SELECT COUNT(*) FROM bookings WHERE slot_id=?", (r["id"],)).fetchone()[0]
        result.append({
            "id": r["id"],
            "title": r["title"],
            "datetime": r["datetime"],
            "capacity": r["capacity"],
            "taken": taken,
            "left": max(0, r["capacity"] - taken),
        })
    return result


def list_bookings(con, slot_id):
    rows = con.execute(
        "SELECT id, name, contact, created_at FROM bookings WHERE slot_id=? ORDER BY id",
        (slot_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def book(con, slot_id, name, contact):
    """Атомарно бронирует место. При переполнении — SlotFull."""
    name = normalize_name(name)
    contact = normalize_contact(contact)
    con.execute("BEGIN IMMEDIATE")
    try:
        slot = con.execute("SELECT capacity FROM slots WHERE id=?", (slot_id,)).fetchone()
        if not slot:
            raise ValidationError("Такого занятия нет. Обновите страницу.", "slot_id")
        taken = con.execute("SELECT COUNT(*) FROM bookings WHERE slot_id=?", (slot_id,)).fetchone()[0]
        if taken >= slot["capacity"]:
            raise SlotFull("На это занятие места закончились.")
        cur = con.execute(
            "INSERT INTO bookings(slot_id, name, contact, created_at) VALUES(?,?,?,?)",
            (slot_id, name, contact, now_iso()),
        )
        con.execute("COMMIT")
        return cur.lastrowid
    except Exception:
        con.execute("ROLLBACK")
        raise
