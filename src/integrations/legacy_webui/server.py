"""
سرور وب legacy (نسخه ۰.۳) — آرشیو برای حفظ قابلیت.
فعال‌سازی: python -m src.integrations.legacy_webui.server
نیازمندی: requirements/legacy_webui.txt
این ماژول مستقل از هسته مرکزی است و entrypoint اصلی (main.py) را تغییر نمی‌دهد.
"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, unquote
import json, mimetypes

STATIC = (Path(__file__).resolve().parent / "static").resolve()

class Handler(BaseHTTPRequestHandler):
    def send_data(self, code, data, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/api/health":
            data = json.dumps({"status":"ok","app":"BEHZAD AI","version":"0.3.0-legacy","mode":"archived"}, ensure_ascii=False).encode()
            return self.send_data(200, data, "application/json; charset=utf-8")
        relative = "index.html" if path == "/" else path[len("/static/"):] if path.startswith("/static/") else None
        if relative is None:
            return self.send_error(404)
        target = (STATIC / relative).resolve()
        if not target.is_relative_to(STATIC) or not target.is_file():
            return self.send_error(404)
        data = target.read_bytes()
        kind = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if kind.startswith("text/") or kind in ("application/javascript","application/json"):
            kind += "; charset=utf-8"
        return self.send_data(200, data, kind)

    def do_POST(self):
        if urlparse(self.path).path != "/api/chat":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length","0"))
            if not 1 <= length <= 20000:
                return self.send_error(413)
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            message = str(payload.get("message","")).strip()
            if not message or len(message) > 4000:
                return self.send_error(400)
            reply = ("پیام شما با موفقیت به سرور legacy رسید.\n\n"
                     "این ماژول صرفاً برای حفظ قابلیت نسخه ۰.۳ آرشیو شده است.")
            data = json.dumps({"ok":True,"mode":"legacy-archived","reply":reply}, ensure_ascii=False).encode()
            return self.send_data(200, data, "application/json; charset=utf-8")
        except (ValueError, UnicodeDecodeError):
            return self.send_error(400)

def run(host="127.0.0.1", port=8001):
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"BEHZAD AI legacy webui on http://{host}:{port}")
    server.serve_forever()

if __name__ == "__main__":
    run()
