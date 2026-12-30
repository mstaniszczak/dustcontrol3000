"""The hub's web server, http://<pi address>:8080

  /            the page for phones: the same as the screen and the knob (webapp/index.html + /api/...)
  /stats       statistics table, no JavaScript; preset ranges or any two dates
  /fw/<file>   the gate controller's program files for updates over Wi-Fi (app.py, gates.py)

With web.pin set in config.yaml the phone page asks for the PIN once (a cookie keeps it for a year) and can then
control everything; without a PIN it only shows the state.  The page is plain HTTP for the local network only:
do not forward this port from the internet."""
import datetime as dt
import hashlib
import hmac
import html
import json
import logging
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import stats as st

log = logging.getLogger("dust.web")
APP_PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "webapp", "index.html")
COOKIE = "dc3k"
LOGIN_TRIES, LOGIN_LOCK_S = 5, 60     # after this many wrong PINs in a row, no login for this long
MAX_STREAMS = 8                       # phones / tabs watching the live state at the same time
STREAM_POLL_S, STREAM_PING_S = 0.25, 15.0
MAX_BODY = 4096

PRESETS = [("day", "today", "day"), ("7", "7 days", 7), ("30", "30 days", 30), ("182", "6 months", 182),
           ("365", "year", 365), ("all", "all time", None)]

CSS = """body{font-family:system-ui,sans-serif;margin:24px;max-width:760px;color:#1c1f24}
h1{font-size:20px} table{border-collapse:collapse;width:100%;margin:14px 0}
th,td{padding:7px 10px;border-bottom:1px solid #dde1e6;text-align:right} th:first-child,td:first-child{text-align:left}
tr.total td{font-weight:700;border-top:2px solid #1c1f24} a.p{margin-right:10px} a.on{font-weight:700}
form{margin:12px 0} .muted{color:#69707a;font-size:13px} svg{width:100%;height:170px}"""


def _parse_date(text):
    try:
        return dt.date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def render(stats, cfg, query):
    now = stats.wall()
    r = (query.get("r") or ["7"])[0]
    d_from = _parse_date((query.get("from") or query.get("od") or [None])[0])
    d_to = _parse_date((query.get("to") or query.get("do") or [None])[0])
    if d_from and d_to and d_from <= d_to:
        t0, t1 = st.date_bounds(d_from, d_to)
        title, r = "%s – %s" % (d_from.isoformat(), d_to.isoformat()), None
    else:
        preset = next((p for p in PRESETS if p[0] == r), PRESETS[1])
        t0, t1 = st.range_bounds(preset[2], now)
        title, r = preset[1], preset[0]
    res = stats.query(t0, t1)
    tot = st.Stats.total(res)
    price = cfg.stats.get("price_per_kwh")
    currency = html.escape(cfg.stats.get("currency", ""))
    out = ["<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>",
           "<title>Dust Control 3000 – statistics</title><style>%s</style>" % CSS,
           "<h1>Dust Control 3000 – energy use: %s</h1><p>" % html.escape(title)]
    for key, label, _ in PRESETS:
        out.append("<a class='p%s' href='?r=%s'>%s</a>" % (" on" if key == r else "", key, label))
    out.append("</p><form method='get'>from <input type='date' name='from' value='%s'> to <input type='date' name='to' value='%s'> "
               "<button>show</button></form>" % (d_from.isoformat() if d_from else "", d_to.isoformat() if d_to else ""))
    out.append("<table><tr><th>Machine</th><th>Energy</th><th>Run time</th><th>Starts</th>%s</tr>"
               % ("<th>Cost</th>" if price else ""))
    def row(label, v, cls=""):
        cost = "<td>%.2f %s</td>" % (v["wh"] / 1000.0 * float(price), currency) if price else ""
        return "<tr%s><td>%s</td><td>%s</td><td>%s</td><td>%d</td>%s</tr>" % (
            cls, html.escape(label), st.fmt_energy(v["wh"]), st.fmt_time(v["run_s"]), v["starts"], cost)
    for name, m in cfg.machines.items():
        out.append(row(m.label, res[name]))
    out.append(row("Total", tot, " class='total'"))
    out.append("</table>")
    days = stats.daily(t0, t1)
    if len(days) > 1:
        peak = max(wh for _, wh in days) or 1.0
        n = len(days)
        bw = 1000.0 / n
        bars = "".join("<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#3b82c4'><title>%s: %s</title></rect>"
                       % (i * bw + bw * 0.1, 150 - 140 * wh / peak, bw * 0.8, 140 * wh / peak, d.isoformat(), st.fmt_energy(wh))
                       for i, (d, wh) in enumerate(days))
        out.append("<svg viewBox='0 0 1000 160' preserveAspectRatio='none'>%s</svg>" % bars)
        out.append("<p class='muted'>Energy per day, %s – %s; tallest bar: %s.</p>"
                   % (days[0][0].isoformat(), days[-1][0].isoformat(), st.fmt_energy(peak)))
    out.append("<p class='muted'>Energy comes from the meters in the Shelly plugs, so it includes standby power. "
               "Range limits are rounded to full hours.</p></html>")
    return "".join(out)


def stats_json(stats, cfg, idx):
    """Statistics for the phone page: one of the screen's ranges, per machine, plus energy per day."""
    idx = int(idx) % len(st.RANGES)
    label, kind = st.RANGES[idx]
    now = stats.wall()
    t0, t1 = st.range_bounds(kind, now)
    res = stats.query(t0, t1)
    tot = st.Stats.total(res)
    price = cfg.stats.get("price_per_kwh")
    rows = [{"label": m.label, "wh": res[n]["wh"], "run_s": res[n]["run_s"], "starts": res[n]["starts"]}
            for n, m in cfg.machines.items()]
    return {"range": idx, "ranges": [r[0] for r in st.RANGES], "rows": rows, "total": tot,
            "cost": None if not price else tot["wh"] / 1000.0 * float(price), "currency": cfg.stats.get("currency", ""),
            "days": [[d.isoformat(), wh] for d, wh in stats.daily(t0, min(t1, now + 1))]}


class Auth:
    """PIN check.  The cookie holds HMAC(secret, PIN): it survives restarts (the secret is kept in a file next to
    the statistics database) and stops working when the PIN changes."""

    def __init__(self, pin, secret_path=None, clock=time.monotonic):
        self.pin, self.clock = pin, clock
        self.secret = self._secret(secret_path) if pin else b""
        self.fails, self.locked_until = 0, 0.0
        self.lock = threading.Lock()

    @staticmethod
    def _secret(path):
        if path:
            try:
                with open(path, "rb") as fh:
                    data = fh.read()
                if len(data) >= 32:
                    return data
            except OSError:
                pass
            data = secrets.token_bytes(32)
            try:
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                return data
            except OSError:
                log.warning("cannot write %s: phones will have to enter the PIN again after a restart", path)
        return secrets.token_bytes(32)

    def token(self):
        return hmac.new(self.secret, self.pin.encode(), hashlib.sha256).hexdigest()

    def ok(self, cookie_header):
        if not self.pin:
            return False
        for part in (cookie_header or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE and hmac.compare_digest(value, self.token()):
                return True
        return False

    def login(self, pin):
        """(ok, message)."""
        with self.lock:
            now = self.clock()
            if now < self.locked_until:
                return False, "too many wrong PINs, wait %d s" % (self.locked_until - now + 1)
            if self.pin and hmac.compare_digest(str(pin), self.pin):
                self.fails = 0
                return True, "ok"
            self.fails += 1
            if self.fails >= LOGIN_TRIES:
                self.fails, self.locked_until = 0, now + LOGIN_LOCK_S
                log.warning("web: %d wrong PINs, login locked for %d s", LOGIN_TRIES, LOGIN_LOCK_S)
                return False, "too many wrong PINs, wait %d s" % LOGIN_LOCK_S
            return False, "wrong PIN"


def start(stats, cfg, port, firmware=None, app=None):
    """Serve the statistics page (stats may be None: no page), the ESP32 program files (firmware) and, with an
    app, the page for phones and its API."""
    web_cfg = (cfg.web if cfg is not None else None) or {}
    pin = web_cfg.get("pin")
    secret_path = None
    if pin and cfg is not None and cfg.stats.get("db_path"):
        secret_path = os.path.join(os.path.dirname(cfg.stats["db_path"]), "web_secret")
    auth = Auth(pin, secret_path)
    page = None
    if app is not None:
        with open(APP_PAGE, "rb") as fh:
            page = fh.read()
    streams = [0]
    streams_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json", headers=()):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, default=str)
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype if ctype != "application/json" else "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _authed(self):
            return auth.ok(self.headers.get("Cookie"))

        def _session(self):
            return {"pin": bool(pin), "authed": self._authed(), "control": self._authed()}

        def _can_read(self):
            return not pin or self._authed()      # without a PIN the state is public on the network, read only

        def _stream(self):
            with streams_lock:
                if streams[0] >= MAX_STREAMS:
                    self._send(503, {"error": "too many open pages"})
                    return
                streams[0] += 1
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                rev, last = None, time.monotonic()
                while True:
                    if app.web_rev != rev and app.web_state is not None:
                        rev = app.web_rev
                        self.wfile.write(b"data: " + json.dumps(app.web_state, default=str).encode() + b"\n\n")
                        self.wfile.flush()
                        last = time.monotonic()
                    elif time.monotonic() - last > STREAM_PING_S:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                        last = time.monotonic()
                    time.sleep(STREAM_POLL_S)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                with streams_lock:
                    streams[0] -= 1

        def do_POST(self):
            url = urlparse(self.path)
            if app is None or not url.path.startswith("/api/"):
                self.send_error(404)
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY or "json" not in (self.headers.get("Content-Type") or ""):
                    raise ValueError
                data = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                self._send(400, {"error": "bad request"})
                return
            if url.path == "/api/login":
                ok, msg = auth.login(data.get("pin", ""))
                if not ok:
                    self._send(403, {"error": msg if pin else "no PIN set: the page is view only"})
                    return
                log.info("web: login from %s", self.client_address[0])
                self._send(200, {"ok": True}, headers=[(
                    "Set-Cookie", "%s=%s; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict" % (COOKIE, auth.token()))])
            elif url.path == "/api/logout":
                self._send(200, {"ok": True}, headers=[("Set-Cookie", "%s=; Path=/; Max-Age=0; SameSite=Strict" % COOKIE)])
            elif url.path == "/api/cmd":
                if not self._authed():
                    self._send(403, {"error": "view only: set web.pin in config.yaml" if not pin else "enter the PIN"})
                    return
                allowed = ("mode", "toggle", "station", "cleaning", "esp_update", "cal")
                cmd = {k: data[k] for k in allowed if k in data}
                if not cmd:
                    self._send(400, {"error": "unknown command"})
                    return
                app.web_command(cmd)
                self._send(200, {"ok": True})
            else:
                self.send_error(404)

        def do_GET(self):
            url = urlparse(self.path)
            if app is not None:
                if url.path in ("/", "/index.html"):
                    self._send(200, page, "text/html; charset=utf-8")
                    return
                if url.path == "/api/session":
                    self._send(200, self._session())
                    return
                if url.path.startswith("/api/"):
                    if not self._can_read():
                        self._send(403, {"error": "enter the PIN"})
                    elif url.path == "/api/state":
                        self._send(200, app.web_state or {})
                    elif url.path == "/api/events":
                        self._stream()
                    elif url.path == "/api/stats" and stats is not None:
                        try:
                            r = int((parse_qs(url.query).get("r") or ["1"])[0])
                            self._send(200, stats_json(stats, cfg, r))
                        except Exception as exc:          # the statistics must never take the service down
                            self._send(500, {"error": str(exc)})
                    else:
                        self.send_error(404)
                    return
            if url.path.startswith("/fw/") and firmware is not None:
                body = firmware.get(url.path[4:])
                if body is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if stats is None or url.path not in (("/stats",) if app is not None else ("/", "/index.html", "/stats")):
                self.send_error(404)
                return
            try:
                body = render(stats, cfg, parse_qs(url.query)).encode("utf-8")
            except Exception as exc:                      # the statistics page must never take the service down
                self.send_error(500, str(exc))
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("0.0.0.0", int(port)), Handler)
    threading.Thread(target=server.serve_forever, name="web-%d" % int(port), daemon=True).start()
    return server
