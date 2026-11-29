"""Energy use and run time of the machines.

Energy source: the `aenergy.total` counter (Wh) of the Shelly plug -- it counts even while the service is down.
If a plug has no counter, energy is integrated from power (power x time between samples).
Run time and the number of starts come from the control logic (machine in the RUNNING state).

Data is stored in SQLite in hourly buckets: (hour, machine) -> Wh, seconds of running, number of starts.
The SD card is written rarely (every flush_s seconds and on the hour); queries add what is still waiting in memory.
"""
import contextlib
import datetime as dt
import os
import sqlite3
import threading
import time

MIN_VALID_EPOCH = 1767225600          # 2026-01-01: an earlier clock = the Pi has not synced its time yet
MAX_INTEGRATION_GAP_S = 10.0

RANGES = [("TODAY", "day"), ("7 DAYS", 7), ("30 DAYS", 30), ("6 MONTHS", 182), ("YEAR", 365), ("ALL TIME", None)]


def range_bounds(kind, now):
    """(from, to) in epoch seconds for a range from RANGES."""
    if kind == "day":
        midnight = dt.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
        return midnight.timestamp(), now
    if kind is None:
        return 0.0, now
    return now - kind * 86400.0, now


def date_bounds(day_from, day_to):
    """Two dates (datetime.date), both inclusive -> (from, to)."""
    t0 = dt.datetime.combine(day_from, dt.time.min).timestamp()
    t1 = dt.datetime.combine(day_to + dt.timedelta(days=1), dt.time.min).timestamp()
    return t0, t1


class Stats:
    def __init__(self, path, machines, wall=time.time, flush_s=300.0):
        self.path = path
        self.machines = list(machines)
        self.wall = wall
        self.flush_s = float(flush_s)
        self._lock = threading.Lock()
        self._pending = {m: [0.0, 0.0, 0] for m in self.machines}     # Wh, s, starts
        self._counter = {}                 # machine -> last counter reading in Wh
        self._power = {}                   # machine -> (power, monotonic time) for integration
        self._running = {}                 # machine -> (running?, monotonic time)
        self._last_flush = None
        self._last_hour = None
        if os.path.dirname(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS energy (hour INTEGER NOT NULL, machine TEXT NOT NULL, "
                       "wh REAL NOT NULL DEFAULT 0, run_s REAL NOT NULL DEFAULT 0, starts INTEGER NOT NULL DEFAULT 0, "
                       "PRIMARY KEY (hour, machine))")

    @contextlib.contextmanager
    def _db(self):
        """Short-lived connection: commits and CLOSES (a bare `with sqlite3.connect()` does not close)."""
        con = sqlite3.connect(self.path, timeout=5)
        try:
            yield con
            con.commit()
        finally:
            con.close()

    # ------------------------------------------------------------ collecting
    def on_counter(self, machine, total_wh):
        """Energy counter of a plug.  The first reading only sets the reference."""
        if machine not in self._pending:
            return
        prev = self._counter.get(machine)
        self._counter[machine] = total_wh
        if prev is None:
            return
        delta = total_wh - prev
        if delta < 0:                      # counter was reset (plug reboot): count from zero
            delta = total_wh
        if 0 < delta < 5000:               # > 5 kWh between two samples is a bad reading, not usage
            with self._lock:
                self._pending[machine][0] += delta

    def on_power(self, machine, watts, mono):
        """Power integration -- only for plugs that report no counter."""
        if machine not in self._pending or machine in self._counter:
            return
        prev = self._power.get(machine)
        self._power[machine] = (watts, mono)
        if prev is None:
            return
        gap = mono - prev[1]
        if 0 < gap <= MAX_INTEGRATION_GAP_S:
            with self._lock:
                self._pending[machine][0] += prev[0] * gap / 3600.0

    def on_running(self, machine, running, mono):
        if machine not in self._pending:
            return
        prev = self._running.get(machine)
        self._running[machine] = (running, mono)
        if prev is None:
            return
        with self._lock:
            if prev[0]:
                self._pending[machine][1] += max(0.0, min(mono - prev[1], MAX_INTEGRATION_GAP_S))
            if running and not prev[0]:
                self._pending[machine][2] += 1

    # ------------------------------------------------------------ writing
    def tick(self, mono):
        now = self.wall()
        if now < MIN_VALID_EPOCH:
            return                         # clock not set yet: keep it in memory
        hour = int(now // 3600)
        if self._last_flush is None:
            self._last_flush, self._last_hour = mono, hour
            return
        if hour != self._last_hour:        # close the old hour before the new one starts
            self.flush(self._last_hour)
            self._last_flush, self._last_hour = mono, hour
        elif mono - self._last_flush >= self.flush_s:
            self.flush(hour)
            self._last_flush = mono

    def flush(self, hour=None):
        now = self.wall()
        if now < MIN_VALID_EPOCH:
            return
        if hour is None:
            hour = int(now // 3600)
        with self._lock:
            rows = [(hour, m, v[0], v[1], v[2]) for m, v in self._pending.items() if v[0] or v[1] or v[2]]
            for v in self._pending.values():
                v[0], v[1], v[2] = 0.0, 0.0, 0
        if not rows:
            return
        with self._db() as db:
            db.executemany("INSERT INTO energy (hour, machine, wh, run_s, starts) VALUES (?, ?, ?, ?, ?) "
                           "ON CONFLICT(hour, machine) DO UPDATE SET wh = wh + excluded.wh, "
                           "run_s = run_s + excluded.run_s, starts = starts + excluded.starts", rows)

    # ------------------------------------------------------------ reading
    def query(self, t0, t1):
        """{machine: {"wh", "run_s", "starts"}} for a time span; buckets are hourly, so the limits are
        rounded to full hours."""
        out = {m: {"wh": 0.0, "run_s": 0.0, "starts": 0} for m in self.machines}
        h0, h1 = int(t0 // 3600), int((t1 - 1) // 3600)
        with self._db() as db:
            for machine, wh, run_s, starts in db.execute(
                    "SELECT machine, SUM(wh), SUM(run_s), SUM(starts) FROM energy "
                    "WHERE hour BETWEEN ? AND ? GROUP BY machine", (h0, h1)):
                if machine in out:
                    out[machine] = {"wh": wh or 0.0, "run_s": run_s or 0.0, "starts": starts or 0}
        now = self.wall()
        if t0 <= now <= t1 + 1:            # the range includes "now": add what is waiting to be written
            with self._lock:
                for m, v in self._pending.items():
                    out[m]["wh"] += v[0]
                    out[m]["run_s"] += v[1]
                    out[m]["starts"] += v[2]
        return out

    def daily(self, t0, t1):
        """[(date, total Wh)] day by day (local time) -- for the chart."""
        days = {}
        h0, h1 = int(t0 // 3600), int((t1 - 1) // 3600)
        with self._db() as db:
            for hour, wh in db.execute("SELECT hour, SUM(wh) FROM energy WHERE hour BETWEEN ? AND ? GROUP BY hour",
                                       (h0, h1)):
                day = dt.date.fromtimestamp(hour * 3600)
                days[day] = days.get(day, 0.0) + (wh or 0.0)
        return sorted(days.items())

    @staticmethod
    def total(result):
        return {"wh": sum(v["wh"] for v in result.values()), "run_s": sum(v["run_s"] for v in result.values()),
                "starts": sum(v["starts"] for v in result.values())}


def fmt_energy(wh):
    return "%.0f Wh" % wh if wh < 1000 else "%.2f kWh" % (wh / 1000.0)


def fmt_time(seconds):
    minutes = int(round(seconds / 60.0))
    return "%d:%02d" % (minutes // 60, minutes % 60)
