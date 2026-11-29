#!/usr/bin/env python3
"""Energy use and run time from the statistics database, in the terminal.

    python3 tools/stats_report.py                         # last 7 days
    python3 tools/stats_report.py --days 30
    python3 tools/stats_report.py --from 2026-11-01 --to 2026-11-14

Reads the database directly; the last few minutes (up to flush_s) may still be waiting in the running service.
"""
import argparse
import datetime as dt
import os
import sys
import time

HUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HUB)
from dustcontrol import config, stats as st          # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=os.path.join(HUB, "config.yaml"))
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--from", dest="day_from")
    ap.add_argument("--to", dest="day_to")
    a = ap.parse_args()
    cfg = config.load(a.config)
    s = st.Stats(cfg.stats["db_path"], list(cfg.machines))
    if a.day_from and a.day_to:
        t0, t1 = st.date_bounds(dt.date.fromisoformat(a.day_from), dt.date.fromisoformat(a.day_to))
        title = "%s – %s" % (a.day_from, a.day_to)
    else:
        t0, t1 = st.range_bounds(a.days, time.time())
        title = "last %d days" % a.days
    res = s.query(t0, t1 - 2)                        # without the (empty) memory of this process
    price, cur = cfg.stats.get("price_per_kwh"), cfg.stats.get("currency", "")
    print("Energy use: %s" % title)
    print("%-12s %12s %10s %6s%s" % ("machine", "energy", "run", "starts", "        cost" if price else ""))
    rows = [(m.label, res[n]) for n, m in cfg.machines.items()] + [("TOTAL", st.Stats.total(res))]
    for label, v in rows:
        cost = "  %8.2f %s" % (v["wh"] / 1000 * float(price), cur) if price else ""
        print("%-12s %12s %10s %6d%s" % (label, st.fmt_energy(v["wh"]), st.fmt_time(v["run_s"]), v["starts"], cost))


if __name__ == "__main__":
    main()
