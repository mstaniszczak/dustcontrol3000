"""Small read-only statistics web page: http://<pi address>:8080
No JavaScript; preset ranges or any two dates.
The same server hands the gate controller its program files for updates over Wi-Fi: /fw/app.py, /fw/gates.py."""
import datetime as dt
import html
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import stats as st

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


def start(stats, cfg, port, firmware=None):
    """Serve the statistics page (stats may be None: no page) and/or the ESP32 program files (firmware)."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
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
            if stats is None or url.path not in ("/", "/index.html"):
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
