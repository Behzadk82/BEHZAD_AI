#!/usr/bin/env python3
import http.server, socketserver
from pathlib import Path
from urllib.parse import urlparse

BASE = Path("/storage/emulated/0/Download/BEHZAD_AI")
DASH = BASE / "dashboard"
DATA = BASE / "reports/batch11/dashboards"
PORT = 8002

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/" or p == "":
            self._serve(DASH / "index.html", "text/html; charset=utf-8")
        elif p.startswith("/data/"):
            fn = p[6:]
            if ".." in fn: return self._404()
            self._serve(DATA / fn, "application/json; charset=utf-8")
        else:
            self._404()
    def _serve(self, path, ct):
        if not path.exists() or not path.is_file(): return self._404()
        try:
            d = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(d)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(d)
        except Exception as e:
            self.send_error(500, str(e))
    def _404(self):
        self.send_response(404); self.end_headers(); self.wfile.write(b"Not Found")
    def log_message(self, fmt, *args):
        print(f"  {fmt % args}")

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

def main():
    print(f"═══ BEHZAD AI Dashboard ═══")
    print(f"  URL: http://127.0.0.1:{PORT}/")
    print(f"  Open in browser. Ctrl+C to stop.\n")
    with Server(("127.0.0.1", PORT), Handler) as httpd:
        try: httpd.serve_forever()
        except KeyboardInterrupt: print("\n  stopped.")

if __name__ == "__main__":
    main()
