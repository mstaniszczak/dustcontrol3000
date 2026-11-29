#!/usr/bin/env python3
"""Render the hub screens to PNG files with the real UI code -- no Raspberry Pi needed.

    python3 hub/tools/render_screens.py                       -> docs/img/screen_*.png
    python3 hub/tools/render_screens.py --config hub/config.yaml --out /tmp/screens --scale 1

Used for the pictures in the documentation; handy to check how your own gate names fit on the screen.
"""
import argparse
import copy
import os
import sys

HUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HUB)
import yaml                                                  # noqa: E402
from PIL import Image                                       # noqa: E402

from dustcontrol import config                              # noqa: E402
from dustcontrol.controller import Controller               # noqa: E402
from dustcontrol.ui import Screen                           # noqa: E402

CAL = [1900, 1100]                                          # made-up calibration for the pictures


def demo_config(path):
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    raw = copy.deepcopy(raw)
    for m in raw["machines"].values():                       # thresholds so the machines count as configured
        m["start_w"], m["stop_w"] = 60.0, 20.0
    return config.parse(raw)


class Demo:
    def __init__(self, cfg):
        self.cfg, self.t = cfg, 0.0
        self.ctl = Controller(cfg, 0.0)
        self.ctl.on_esp_online(True, 0.0)
        for name in cfg.machines:
            self.ctl.on_shelly_online(name, True, 0.0)

    def power(self, watts):
        """watts: {machine: W}; machines not listed draw a little standby power."""
        for _ in range(4):
            self.t += 0.5
            for name in self.cfg.machines:
                self.ctl.on_power(name, watts.get(name, 3.0), self.t)
            self.ctl.tick(self.t)

    def settle(self):
        """The ESP32 reports every gate where the hub wants it."""
        names = self.cfg.gate_names
        self.ctl.on_gate_state({g: "OPEN" if g in self.ctl.target else "CLOSED" for g in names}, True, self.t,
                               uncal=[], cal={g: list(CAL) for g in names})
        self.t += 0.1
        self.ctl.tick(self.t)

    def snap(self, notice=None):
        s = self.ctl.snapshot(self.t)
        if notice is not None:
            s["notice"] = notice
        return s


def save(img, out, name, scale):
    if scale != 1:
        img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    path = os.path.join(out, "screen_%s.png" % name)
    img.save(path)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=os.path.join(HUB, "config.example.yaml"))
    ap.add_argument("--out", default=os.path.join(HUB, "..", "docs", "img"))
    ap.add_argument("--scale", type=int, default=2)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cfg = demo_config(a.config)
    machines = list(cfg.machines)
    benches = list(cfg.stations)

    # 1. AUTO, a machine running: its gate is open, the vacuum runs
    d = Demo(cfg)
    d.power({machines[0]: 742.0})
    d.settle()
    save(Screen().render(d.snap()), a.out, "auto_machine", a.scale)

    # 2. AUTO, nothing running: only the idle gate is open, the vacuum is off
    d = Demo(cfg)
    d.power({})
    d.settle()
    save(Screen().render(d.snap()), a.out, "auto_idle", a.scale)

    # 3. AUTO, a bench remote pressed
    d = Demo(cfg)
    d.power({})
    d.ctl.on_button(benches[1 if len(benches) > 1 else 0], d.t)
    d.ctl.tick(d.t)
    d.settle()
    save(Screen().render(d.snap()), a.out, "auto_bench", a.scale)

    # 4. MANUAL, two gates opened by hand, cursor on a gate
    d = Demo(cfg)
    d.power({})
    d.settle()
    d.ctl.set_mode("MANUAL", d.t)
    d.ctl.manual_toggle(cfg.gates[2].name, d.t)
    d.ctl.tick(d.t)
    d.settle()
    scr = Screen()
    scr.cursor = 2
    save(scr.render(d.snap(notice="HOLD ON A GATE = CALIBRATE")), a.out, "manual", a.scale)

    # 5. CALIBRATE
    d = Demo(cfg)
    d.power({})
    d.settle()
    scr = Screen()
    scr.cal_enter(d.ctl, cfg.gates[0])
    scr.cal_adjust, scr.cal_us, scr.cal_moved = True, 1730, True
    d.ctl.gate_state[cfg.gates[0].name] = "UNKNOWN"           # a jogged servo: position not OPEN / CLOSED
    save(scr.render_cal(d.snap()), a.out, "calibrate", a.scale)

    # 6. ALARMS: two machines at once, one plug silent
    d = Demo(cfg)
    d.power({machines[0]: 690.0, machines[1]: 310.0})
    d.settle()
    d.t += 20.0
    for name in machines:
        if name != machines[-1]:
            d.ctl.on_power(name, {machines[0]: 690.0, machines[1]: 310.0}.get(name, 3.0), d.t)
    d.ctl.tick(d.t)
    snap = d.snap()
    scr = Screen()
    save(scr.render(snap), a.out, "alarm_footer", a.scale)
    save(scr.render_alarms(snap), a.out, "alarms", a.scale)

    # 7. STATISTICS
    view = {"range": "30 DAYS", "total_wh": 0.0, "total_run_s": 0.0, "currency": "EUR", "cost": None, "rows": []}
    demo = [(31400, 41 * 3600), (8800, 17 * 3600 + 20 * 60), (2100, 3 * 3600 + 5 * 60), (16200, 12 * 3600 + 45 * 60)]
    for (wh, run_s), m in zip(demo, cfg.machines.values()):
        view["rows"].append({"label": m.label, "wh": wh, "run_s": run_s})
    view["total_wh"] = sum(r["wh"] for r in view["rows"])
    view["total_run_s"] = sum(r["run_s"] for r in view["rows"])
    view["cost"] = view["total_wh"] / 1000.0 * 0.30
    save(Screen().render_stats(view), a.out, "statistics", a.scale)


if __name__ == "__main__":
    main()
