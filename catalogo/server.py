"""Tiny web server: the app (web/), the catalogue (/api/catalog) and the posters (/covers/…).

No framework, Python standard library only. API keys stay here: the browser only ever sees the finished lists.
"""
import base64
import gzip
import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .builder import Builder
from .config import Config

log = logging.getLogger("catalogo")
WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
COVER_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}\.(jpg|svg)$")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json", ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml",
         ".png": "image/png", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8"}
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
       "manifest-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class State:
    def __init__(self, cfg):
        self.cfg = cfg
        self.builder = Builder(cfg)
        self.lock = threading.Lock()
        self.building = False
        self.last_error = None
        self.last_build = None
        self.cache = None  # (etag, raw json bytes, gzipped bytes)

    def load_cache(self):
        try:
            with open(self.builder.out, "rb") as fh:
                raw = fh.read()
        except OSError:
            return
        self.cache = (hashlib.sha1(raw).hexdigest()[:16], raw, gzip.compress(raw, 6))

    def refresh(self):
        with self.lock:
            if self.building:
                return False
            self.building = True
        try:
            t0 = time.time()
            self.builder.build()
            self.last_build, self.last_error = time.time(), None
            self.load_cache()
            log.info("catalogue rebuilt in %.1fs", time.time() - t0)
        except Exception as e:
            self.last_error = str(e)[:300]
            log.exception("catalogue build failed")
        finally:
            self.building = False
        return True

    def scheduler(self):
        while True:
            self.refresh()
            time.sleep(max(0.25, self.cfg.refresh_hours) * 3600)


def make_handler(state):
    cfg = state.cfg
    need_auth = bool(cfg.app_password)
    expected = "Basic " + base64.b64encode(f"{cfg.app_username or 'catalogo'}:{cfg.app_password}".encode()).decode()

    class Handler(BaseHTTPRequestHandler):
        server_version = "catalogo/" + __version__
        sys_version = ""

        def log_message(self, fmt, *args):
            log.debug("%s %s", self.address_string(), fmt % args)

        def headers_common(self):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", CSP)

        def send(self, code, body=b"", ctype="text/plain; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.headers_common()
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def authorised(self):
            if not need_auth:
                return True
            got = self.headers.get("Authorization", "")
            if hmac.compare_digest(got.encode(), expected.encode()):
                return True
            self.send(401, b"Login required", extra={"WWW-Authenticate": 'Basic realm="Catalogo", charset="UTF-8"'})
            return False

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/healthz":
                return self.send(200, b"ok")
            if not self.authorised():
                return
            if path == "/api/catalog":
                return self.catalog()
            if path == "/api/status":
                return self.status()
            if path.startswith("/covers/"):
                return self.cover(path[len("/covers/"):])
            return self.static(path)

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if not self.authorised():
                return
            if path == "/api/refresh":
                # simple CSRF guard: browsers cannot send this header cross-site without a preflight we never allow
                if self.headers.get("X-Catalogo") != "1":
                    return self.send(403, b"Forbidden")
                started = not state.building
                if started:
                    threading.Thread(target=state.refresh, daemon=True).start()
                return self.send(202, json.dumps({"started": started}).encode(), "application/json")
            self.send(404, b"Not found")

        def catalog(self):
            if not state.cache:
                return self.send(503, json.dumps({"building": state.building, "error": state.last_error}).encode(),
                                 "application/json", {"Retry-After": "5", "Cache-Control": "no-store"})
            etag, raw, gz = state.cache
            tag = f'"{etag}"'
            if self.headers.get("If-None-Match") == tag:
                return self.send(304, extra={"ETag": tag})
            extra = {"ETag": tag, "Cache-Control": "no-cache"}
            if "gzip" in self.headers.get("Accept-Encoding", ""):
                extra["Content-Encoding"] = "gzip"
                extra["Vary"] = "Accept-Encoding"
                return self.send(200, gz, "application/json; charset=utf-8", extra)
            return self.send(200, raw, "application/json; charset=utf-8", extra)

        def status(self):
            body = {"version": __version__, "building": state.building, "last_error": state.last_error,
                    "enabled": cfg.enabled(), "demo": cfg.demo, "refresh_hours": cfg.refresh_hours,
                    "auth": need_auth, "has_catalog": bool(state.cache)}
            self.send(200, json.dumps(body).encode(), "application/json", {"Cache-Control": "no-store"})

        def cover(self, name):
            if not COVER_RE.match(name):
                return self.send(404, b"Not found")
            p = os.path.join(state.builder.covers, name)
            try:
                with open(p, "rb") as fh:
                    data = fh.read()
            except OSError:
                return self.send(404, b"Not found")
            self.send(200, data, TYPES[os.path.splitext(name)[1]], {"Cache-Control": "public, max-age=604800"})

        def static(self, path):
            rel = "index.html" if path in ("", "/") else path.lstrip("/")
            full = os.path.realpath(os.path.join(WEB, rel))
            if not full.startswith(os.path.realpath(WEB) + os.sep) or not os.path.isfile(full):
                return self.send(404, b"Not found")
            ext = os.path.splitext(full)[1].lower()
            ctype = TYPES.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream"
            with open(full, "rb") as fh:
                data = fh.read()
            cache = "no-cache" if ext in (".html", ".js", ".css", ".webmanifest") else "public, max-age=86400"
            self.send(200, data, ctype, {"Cache-Control": cache})

    return Handler


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper(), format="%(asctime)s %(levelname)s %(message)s")
    cfg = Config.from_env()
    os.makedirs(cfg.data_dir, exist_ok=True)
    state = State(cfg)
    state.load_cache()
    on = [k for k, v in cfg.enabled().items() if v]
    log.info("Catálogo %s on port %d; demo=%s; sources: %s", __version__, cfg.port, cfg.demo, ", ".join(on) or "none")
    if not on and not cfg.demo:
        log.warning("No source configured: set DEMO=true to try the app, or fill in .env (see .env.example)")
    threading.Thread(target=state.scheduler, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", cfg.port), make_handler(state))
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
