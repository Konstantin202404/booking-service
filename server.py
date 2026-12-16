"""Сервис записи на занятие — локальный учебный сервер (Python stdlib + SQLite)."""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

import booking

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/admin": ("admin.html", "text/html; charset=utf-8"),
    "/admin.html": ("admin.html", "text/html; charset=utf-8"),
    "/admin.js": ("admin.js", "text/javascript; charset=utf-8"),
}


def make_server(host="127.0.0.1", port=8780, data_dir=None):
    data_path = Path(data_dir or (ROOT / "runtime"))
    data_path.mkdir(parents=True, exist_ok=True)
    db_path = data_path / "booking.sqlite3"

    setup = booking.connect(db_path)
    booking.init_db(setup)
    setup.close()

    lock = threading.Lock()
    origin = f"http://127.0.0.1:{port}"
    authority = f"127.0.0.1:{port}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, data, mime="application/json; charset=utf-8"):
            if isinstance(data, (dict, list)):
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            else:
                raw = data
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(raw)

        def check_host(self):
            if self.headers.get("Host") != authority:
                self.send(403, {"error": "Откройте точный локальный адрес из терминала."})
                return False
            return True

        def do_GET(self):
            if not self.check_host():
                return
            parts = urlsplit(self.path)
            path = parts.path
            if path == "/api/health":
                self.send(200, {"ok": True, "mode": "local-training"})
                return
            if path == "/api/slots":
                con = booking.connect(db_path)
                try:
                    with lock:
                        self.send(200, {"slots": booking.list_slots(con)})
                finally:
                    con.close()
                return
            if path.startswith("/api/slots/") and path.endswith("/bookings"):
                try:
                    slot_id = int(path.split("/")[3])
                except (IndexError, ValueError):
                    self.send(400, {"error": "Неверный номер занятия."})
                    return
                con = booking.connect(db_path)
                try:
                    with lock:
                        self.send(200, {"bookings": booking.list_bookings(con, slot_id)})
                finally:
                    con.close()
                return
            if path in STATIC:
                fname, mime = STATIC[path]
                file = WEB / fname
                if not file.is_file():
                    self.send(404, {"error": "Страница не найдена."})
                    return
                self.send(200, file.read_bytes(), mime)
                return
            self.send(404, {"error": "Страница не найдена."})

        def do_POST(self):
            if not self.check_host():
                return
            path = urlsplit(self.path).path
            if self.headers.get("Origin") != origin:
                self.send(403, {"error": "Действие разрешено только из локального приложения."})
                return
            if path != "/api/bookings":
                self.send(404, {"error": "Действие не найдено."})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 16_384:
                    raise ValueError("Неверный размер запроса.")
                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    raise ValueError("Ожидается JSON.")
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("Неверный формат запроса.")
                con = booking.connect(db_path)
                try:
                    with lock:
                        booking_id = booking.book(con, body.get("slot_id"), body.get("name"), body.get("contact"))
                        slots = booking.list_slots(con)
                finally:
                    con.close()
                slot = next((s for s in slots if s["id"] == body.get("slot_id")), None)
                self.send(201, {"booking_id": booking_id, "slot": slot})
            except booking.SlotFull as e:
                self.send(409, {"error": str(e)})
            except booking.ValidationError as e:
                payload = {"error": str(e)}
                if e.field:
                    payload["field"] = e.field
                self.send(400, payload)
            except (ValueError, json.JSONDecodeError):
                self.send(400, {"error": "Проверьте данные формы."})
            except OSError:
                self.send(500, {"error": "Не удалось сохранить запись. Проверьте папку runtime."})

    return ThreadingHTTPServer((host, port), Handler)


def main():
    p = argparse.ArgumentParser(description="Локальный сервис записи на занятие")
    p.add_argument("--port", type=int, default=8780)
    p.add_argument("--data-dir", type=Path)
    args = p.parse_args()
    if not 1024 <= args.port <= 65535:
        p.error("Порт должен быть 1024–65535.")
    try:
        server = make_server("127.0.0.1", args.port, args.data_dir)
    except OSError:
        p.error("Порт занят. Запустите с --port 8781.")
    print(f"Сервис записи: http://127.0.0.1:{args.port}", flush=True)
    print(f"Админка: http://127.0.0.1:{args.port}/admin", flush=True)
    print("Остановка: Ctrl+C. Данные — в runtime/booking.sqlite3.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
