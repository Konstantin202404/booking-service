import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

import booking


def fresh_db(path):
    con = booking.connect(path)
    booking.init_db(con)
    return con


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "booking.sqlite3"
        self.con = fresh_db(self.db)

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def test_seed_three_slots(self):
        slots = booking.list_slots(self.con)
        self.assertEqual(len(slots), 3)
        for s in slots:
            self.assertEqual(s["left"], s["capacity"])

    def test_book_reduces_free_places(self):
        slot = booking.list_slots(self.con)[0]
        bid = booking.book(self.con, slot["id"], "  Алексей ", " client@example.com ")
        self.assertIsInstance(bid, int)
        after = booking.list_slots(self.con)[0]
        self.assertEqual(after["left"], slot["left"] - 1)
        rows = booking.list_bookings(self.con, slot["id"])
        self.assertEqual(rows[0]["name"], "Алексей")
        self.assertEqual(rows[0]["contact"], "client@example.com")

    def test_last_seat_only_once(self):
        self.con.execute("INSERT INTO slots(title, datetime, capacity) VALUES('Один','2026-12-22 10:00',1)")
        sid = self.con.execute("SELECT id FROM slots WHERE title='Один'").fetchone()[0]
        booking.book(self.con, sid, "Первый", "11111")
        with self.assertRaises(booking.SlotFull):
            booking.book(self.con, sid, "Второй", "client2@example.com")

    def test_validation(self):
        sid = booking.list_slots(self.con)[0]["id"]
        cases = [
            (dict(name="", contact="client@example.com"), "name"),
            (dict(name="А", contact="client@example.com"), "name"),
            (dict(name="а" * 61, contact="client@example.com"), "name"),
            (dict(name="Имя", contact="   "), "contact"),
            (dict(name="Имя", contact="abc"), "contact"),
            (dict(name="Имя", contact="без собаки"), "contact"),
        ]
        for kwargs, field in cases:
            with self.subTest(field=field, **kwargs):
                with self.assertRaises(booking.ValidationError) as ctx:
                    booking.book(self.con, sid, kwargs["name"], kwargs["contact"])
                self.assertEqual(ctx.exception.field, field)

    def test_boundaries_allowed(self):
        sid = booking.list_slots(self.con)[0]["id"]
        # имя 2 и 60, контакт с телефоном/почтой
        booking.book(self.con, sid, "Ян", "12345")
        booking.book(self.con, sid, "я" * 60, "user@example.com")

    def test_persistence_after_reconnect(self):
        slot = booking.list_slots(self.con)[0]
        booking.book(self.con, slot["id"], "Мария", "maria@example.com")
        self.con.close()
        self.con = fresh_db(self.db)  # новый коннект = «перезапуск»
        rows = booking.list_bookings(self.con, slot["id"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Мария")

    def test_concurrent_last_seat(self):
        self.con.execute("INSERT INTO slots(title, datetime, capacity) VALUES('Гонка','2026-12-23 10:00',1)")
        sid = self.con.execute("SELECT id FROM slots WHERE title='Гонка'").fetchone()[0]
        results = []
        barrier = threading.Barrier(2)

        def worker(name):
            con = booking.connect(self.db)
            try:
                barrier.wait()
                booking.book(con, sid, name, "12345")
                results.append("ok")
            except booking.SlotFull:
                results.append("full")
            finally:
                con.close()

        threads = [threading.Thread(target=worker, args=("Первый",)), threading.Thread(target=worker, args=("Второй",))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(results.count("full"), 1)
        self.assertEqual(len(booking.list_bookings(self.con, sid)), 1)


if __name__ == "__main__":
    unittest.main()
