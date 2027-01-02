"""System tests on a fake bus: the hub service + the real gate logic from the firmware's gates.py + fake plugs.

Run:  cd hub && python3 -m unittest discover -s tests -v
"""
import copy
import datetime as dt
import json
import os
import tempfile
import unittest

import sim                                             # sets sys.path
import yaml

from dustcontrol import config, firmware, shelly, stats as st, web
from dustcontrol.app import App
from dustcontrol.ui import Screen

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "test_config.yaml"), encoding="utf-8") as fh:
    RAW = yaml.safe_load(fh)

CAL = {"open_us": 1900, "closed_us": 1100}


def make_cfg(**system):
    raw = copy.deepcopy(RAW)
    for m in raw["machines"].values():
        m["start_w"], m["stop_w"] = 60.0, 20.0
    raw["system"].update(system)
    return config.parse(raw)


EPOCH0 = dt.datetime(2027, 3, 10, 9, 0, 0).timestamp()      # "now" in the tests: 10 March 2027, 09:00 local time


class World:
    def __init__(self, cfg=None, calibrated=None, esp=True,
                 with_stats=False, counter=True, firmware=None):
        self.cfg = cfg or make_cfg()
        self.clock = sim.Clock()
        self.wall = lambda: EPOCH0 + self.clock.t
        self.stats = self.screen = None
        if with_stats:
            self.db_path = os.path.join(tempfile.mkdtemp(), "stats.db")
            self.stats = st.Stats(self.db_path, list(self.cfg.machines), wall=self.wall, flush_s=60)
            self.screen = Screen()
        self.bus = sim.FakeBus()
        order = self.cfg.gate_names
        calibrated = order if calibrated is None else calibrated
        gates = {n: (dict(pin=1, **CAL) if n in calibrated else {"pin": 1, "open_us": None, "closed_us": None})
                 for n in order}
        self.shelly = {name: sim.FakeShelly(self.bus, m.shelly, clock=self.clock, counter=counter)
                       for name, m in self.cfg.machines.items()}
        self.esp = sim.FakeEsp(self.bus, self.clock, gates, order) if esp else None
        ref = [None]
        self.app = App(self.cfg, sim.BusAdapter(self.bus, ref), clock=self.clock, stats=self.stats,
                       screen=self.screen, display=sim.FrameSink() if self.screen else None,
                       firmware=firmware, fw_port=8080)
        ref[0] = self.app
        self.app.on_connect()
        self.run(1.0)

    def run(self, seconds, dt=0.1):
        for _ in range(int(round(seconds / dt))):
            self.clock.t += dt
            self.app.step()

    @property
    def ctl(self):
        return self.app.ctl

    def open_gates(self):
        return sorted(g for g, s in self.esp.bank.state.items() if s == "OPEN")

    def vacuum_requests(self):
        return [p.decode() for t, p in self.bus.log if t == "dust/vacuum/request"]


class TestAuto(unittest.TestCase):
    def test_idle(self):
        w = World()
        self.assertEqual(w.open_gates(), ["bench1"])
        self.assertFalse(w.ctl.vacuum)
        self.assertEqual(w.ctl.alarms, [])

    def test_machine_start_and_stop(self):
        w = World()
        w.shelly["bandsaw"].set(450)
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bandsaw"])
        self.assertTrue(w.ctl.vacuum)
        w.shelly["bandsaw"].set(2)
        w.run(3.0)                                      # stop detected, run-on time
        self.assertEqual(w.open_gates(), ["bandsaw"])
        self.assertTrue(w.ctl.vacuum)
        w.run(w.cfg.run_on_s + 2.0)
        self.assertEqual(w.open_gates(), ["bench1"])
        self.assertFalse(w.ctl.vacuum)
        self.assertEqual(w.vacuum_requests()[-2:], ["ON", "OFF"])

    def test_open_before_close_and_one_servo_at_a_time(self):
        w = World()
        w.esp.snapshots.clear()
        w.shelly["scroll_saw"].set(120)
        w.run(1.0)
        for snap in w.esp.snapshots:                    # never "everything closed"
            self.assertTrue(any(s == "OPEN" for s in snap["gates"].values()), snap)
        self.assertEqual(w.esp.hw.max_attached, 1)
        self.assertEqual(w.esp.hw.attached, set())      # signal cut after the move

    def test_vacuum_waits_for_gates(self):
        w = World()
        w.shelly["drill_press"].set(300)
        w.run(1.5)
        log = w.bus.log
        settled = [i for i, (t, p) in enumerate(log) if t == "dust/gates/state"
                   and json.loads(p)["settled"] and json.loads(p)["target"] == ["drill_press"]]
        on = [i for i, (t, p) in enumerate(log) if t == "dust/vacuum/request" and p == b"ON"]
        self.assertTrue(settled and on)
        self.assertGreater(on[0], settled[0])           # vacuum only after the gates are confirmed

    def test_two_machines(self):
        w = World()
        w.shelly["bandsaw"].set(400)
        w.run(1.0)
        w.shelly["drill_press"].set(300)
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bandsaw", "drill_press"])
        self.assertTrue(any("2 MACHINES RUNNING" in a for a in w.ctl.alarms))
        w.shelly["bandsaw"].set(0)
        w.run(w.cfg.run_on_s + 4.0)
        self.assertEqual(w.open_gates(), ["drill_press"])

    def test_hysteresis_and_short_spike(self):
        w = World()
        w.shelly["bandsaw"].set(40)                       # between stop_w and start_w: nothing happens
        w.run(2.0)
        self.assertEqual(w.open_gates(), ["bench1"])
        w.shelly["bandsaw"].set(500)                      # spike shorter than start_delay_s
        w.clock.t += 0.1
        w.app.step()
        w.shelly["bandsaw"].set(0)
        w.run(2.0)
        self.assertEqual(w.open_gates(), ["bench1"])
        w.shelly["bandsaw"].set(500)
        w.run(1.0)
        w.shelly["bandsaw"].set(40)                       # dropping into the hysteresis band does not stop it
        w.run(5.0)
        self.assertEqual(w.open_gates(), ["bandsaw"])

    def test_shelly_goes_silent_while_running(self):
        w = World(make_cfg(unknown_timeout_s=60))
        w.shelly["bandsaw"].set(400)
        w.run(1.0)
        w.shelly["bandsaw"].alive = False
        w.run(20.0)
        self.assertEqual(w.open_gates(), ["bandsaw"])     # an old sample closes nothing
        self.assertTrue(any("NO DATA: BANDSAW" in a for a in w.ctl.alarms))
        w.run(60.0 + w.cfg.run_on_s)
        self.assertEqual(w.open_gates(), ["bench1"])  # ...but not forever
        self.assertFalse(w.ctl.vacuum)

    def test_unconfigured_machine_is_ignored(self):
        raw = copy.deepcopy(RAW)                        # null thresholds, as in the shipped config
        w = World(config.parse(raw))
        w.shelly["bandsaw"].set(900)
        w.run(2.0)
        self.assertEqual(w.open_gates(), ["bench1"])
        self.assertTrue(any("NO THRESHOLDS" in a for a in w.ctl.alarms))

    def test_button(self):
        w = World()
        w.bus.client(lambda t, p: None).publish("dust/button/bench1", "press")
        w.run(0.5)
        self.assertTrue(w.ctl.cleaning and w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench1"])
        w.shelly["scroll_saw"].set(700)                       # the machine takes over the extraction
        w.run(1.0)
        self.assertFalse(w.ctl.cleaning)
        self.assertEqual(w.open_gates(), ["scroll_saw"])
        w.bus.client(lambda t, p: None).publish("dust/button/bench1", "press")
        w.run(0.5)
        self.assertFalse(w.ctl.cleaning)                # button ignored, the machine's gate stays
        self.assertEqual(w.open_gates(), ["scroll_saw"])

    def test_benches(self):
        w = World()
        c = w.bus.client(lambda t, p: None)
        c.publish("dust/button/bench2", "press")        # remote of the second bench
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bench2"])
        self.assertTrue(w.ctl.vacuum and w.ctl.station == "bench2")
        w.app.events.put(("button", "bench3"))          # hub button: switches to bench 3
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bench3"])
        self.assertTrue(w.ctl.vacuum)
        self.assertFalse(any(all(s == "CLOSED" for s in snap["gates"].values())
                             for snap in w.esp.snapshots))                # never everything closed
        w.app.events.put(("button", "bench3"))          # second press switches off
        w.run(1.0)
        self.assertFalse(w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench1"])    # back to the idle gate
        c.publish("dust/button/nope", "press")          # unknown station does nothing
        w.run(0.5)
        self.assertFalse(w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench1"])
        w.app.events.put(("button", "bench3"))
        w.run(1.0)
        w.shelly["bandsaw"].set(400)                      # the machine takes the extraction from the bench
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bandsaw"])
        self.assertIsNone(w.ctl.station)
        w.shelly["bandsaw"].set(0)
        w.run(w.cfg.run_on_s + 3)
        self.assertFalse(w.ctl.vacuum)                  # after the machine, bench extraction does not come back by itself
        self.assertEqual(w.open_gates(), ["bench1"])

    def test_bench_button_in_manual_opens_its_gate_and_starts_vacuum(self):
        w = World()
        c = w.bus.client(lambda t, p: None)
        c.publish("dust/system/cmd", json.dumps({"mode": "MANUAL"}))
        w.run(0.3)
        c.publish("dust/button/bench2", "press")
        w.run(6.0)
        self.assertTrue(w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench2"])    # bench gate open, the others closed
        c.publish("dust/button/bench3", "press")        # another bench: switch over
        w.run(6.0)
        self.assertTrue(w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench3"])
        c.publish("dust/button/bench3", "press")        # second press: vacuum stops, gate stays
        w.run(1.0)
        self.assertFalse(w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench3"])

    def test_bench_button_in_manual_leaves_running_machine_gate_open(self):
        w = World()
        c = w.bus.client(lambda t, p: None)
        c.publish("dust/system/cmd", json.dumps({"mode": "MANUAL"}))
        c.publish("dust/system/cmd", json.dumps({"toggle": "bandsaw"}))
        w.run(3.0)
        w.shelly["bandsaw"].set(432)                      # machine running
        w.run(3.0)
        c.publish("dust/button/bench2", "press")
        w.run(6.0)
        self.assertIn("bandsaw", w.open_gates())          # the button does not close a running machine's gate
        self.assertIn("bench2", w.open_gates())
        self.assertTrue(w.ctl.vacuum)

    def test_vacuum_row_in_manual_switches_only_the_vacuum(self):
        w = World()
        c = w.bus.client(lambda t, p: None)
        c.publish("dust/system/cmd", json.dumps({"mode": "MANUAL"}))
        w.run(0.3)
        c.publish("dust/system/cmd", json.dumps({"cleaning": "toggle"}))
        w.run(1.0)
        self.assertTrue(w.ctl.vacuum)
        self.assertEqual(w.open_gates(), ["bench1"])
        c.publish("dust/system/cmd", json.dumps({"cleaning": "toggle"}))
        w.run(0.5)
        self.assertFalse(w.ctl.vacuum)

    def test_screen_fits_all_rows_and_bench_click(self):
        w = World(with_stats=True)
        scr = w.screen
        img = scr.render(w.ctl.snapshot(w.clock()))
        n = len(w.cfg.gates)
        self.assertEqual(scr.n, n)
        self.assertEqual(n, 7)
        px = img.load()
        from dustcontrol import ui
        row_h = (ui.FOOT_Y - ui.HEAD_H) // (n + 1)
        self.assertLessEqual(ui.HEAD_H + (n + 1) * row_h, ui.FOOT_Y)       # gates + VACUUM above the footer
        for i in range(n + 1):                              # every row has some text
            y0 = ui.HEAD_H + i * row_h
            self.assertTrue(any(px[x, y] != ui.BG for x in range(20, 140) for y in range(y0 + 2, y0 + row_h - 2)), i)
        for _ in range(20):                             # the cursor walks -1..6 and wraps
            scr.move(1)
            self.assertIn(scr.cursor, range(-1, n + 2))
        scr.cursor = w.cfg.gate_names.index("bench2")
        scr.click(w.ctl, w.clock())
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bench2"])
        scr.cursor = n                                  # VACUUM: switches off
        scr.click(w.ctl, w.clock())
        w.run(1.0)
        self.assertFalse(w.ctl.vacuum)

    def test_key_filter(self):
        from dustcontrol.ui import KeyFilter
        f = KeyFilter(min_press_s=0.025, lockout_s=0.15)
        f.press(1.000)
        self.assertEqual(f.release(1.080)[0], True)             # ordinary 80 ms click
        f.press(1.085)                                          # contact bounce 5 ms after release
        ok, dur, why = f.release(1.140)
        self.assertFalse(ok)
        self.assertIn("bounce", why)
        f.press(2.000)                                          # 3 ms noise spike
        ok, dur, why = f.release(2.003)
        self.assertFalse(ok)
        self.assertEqual(why, "too short")
        f.press(2.500)
        self.assertTrue(f.release(2.600)[0])                    # the next real click passes
        self.assertFalse(f.release(2.700)[0])                   # release without a press

    def test_click_not_taken_while_turning(self):
        from dustcontrol.ui import turned_during
        self.assertTrue(turned_during(10.000, 10.038, [10.097], 0.15))     # case from a log: rotation 59 ms after the "click"
        self.assertTrue(turned_during(10.000, 10.038, [9.900], 0.15))      # rotation just before
        self.assertFalse(turned_during(10.000, 10.080, [9.500, 10.400], 0.15))
        self.assertFalse(turned_during(10.000, 10.080, [], 0.15))

    def test_esp_offline(self):
        w = World(esp=False)
        self.assertIn("ESP32 OFFLINE", w.ctl.alarms)
        w.shelly["bandsaw"].set(400)
        w.run(2.0)
        self.assertFalse(w.ctl.vacuum)                  # no vacuum without gate confirmation
        self.assertIn("WAITING FOR GATES", w.ctl.alarms)
        w2 = World()
        w2.shelly["bandsaw"].set(400)
        w2.run(1.0)
        w2.esp.die()
        w2.run(2.0)
        self.assertTrue(w2.ctl.vacuum)                  # never stopped while running
        self.assertIn("ESP32 OFFLINE", w2.ctl.alarms)

    def test_uncalibrated_gate(self):
        w = World(calibrated=("bench1", "bandsaw"))
        self.assertIn("GATE NOT CALIBRATED", w.ctl.alarms)
        w.shelly["drill_press"].set(300)                      # drill_press press gate not calibrated
        w.run(2.0)
        self.assertEqual(w.open_gates(), ["bench1"])  # the ESP32 stays on the default and closes nothing blindly
        self.assertFalse(w.ctl.vacuum)
        self.assertIn("WAITING FOR GATES", w.ctl.alarms)

    def test_nothing_calibrated_moves_nothing(self):
        w = World(calibrated=())
        w.shelly["bandsaw"].set(400)
        w.run(2.0)
        self.assertEqual(w.esp.hw.history, [])


class TestManual(unittest.TestCase):
    def test_manual(self):
        w = World()
        c = w.bus.client(lambda t, p: None)
        c.publish("dust/system/cmd", json.dumps({"mode": "MANUAL"}))
        w.run(0.3)
        self.assertEqual(w.ctl.mode, "MANUAL")
        c.publish("dust/system/cmd", json.dumps({"toggle": "scroll_saw"}))
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bench1", "scroll_saw"])
        c.publish("dust/system/cmd", json.dumps({"toggle": "bench1"}))
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["scroll_saw"])
        c.publish("dust/system/cmd", json.dumps({"toggle": "scroll_saw"}))     # the last open gate cannot be closed
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["scroll_saw"])
        w.shelly["bandsaw"].set(400)                      # in MANUAL the plugs do not move gates, but there is an alarm
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["scroll_saw"])
        self.assertTrue(any("BANDSAW: GATE CLOSED" in a for a in w.ctl.alarms))
        c.publish("dust/system/cmd", json.dumps({"mode": "AUTO"}))
        w.run(1.0)
        self.assertEqual(w.open_gates(), ["bandsaw"])


class TestShellyParsing(unittest.TestCase):
    P = {"shelly-bandsaw": "bandsaw"}

    def test_status_topic(self):
        self.assertEqual(shelly.parse("shelly-bandsaw/status/pm1:0", b'{"id":0,"apower":12.5}', self.P),
                         ("shelly-bandsaw", "power", 12.5, None))
        self.assertEqual(shelly.parse("shelly-bandsaw/status/switch:0",
                                      b'{"id":0,"output":true,"apower":3,"aenergy":{"total":77.5}}', self.P),
                         ("shelly-bandsaw", "power", 3.0, 77.5))

    def test_notify(self):
        msg = b'{"src":"x","method":"NotifyStatus","params":{"ts":1.0,"pm1:0":{"id":0,"apower":918.63}}}'
        self.assertEqual(shelly.parse("shelly-bandsaw/events/rpc", msg, self.P), ("shelly-bandsaw", "power", 918.63, None))
        msg = b'{"src":"x","method":"NotifyStatus","params":{"ts":1.0,"pm1:0":{"id":0,"voltage":230}}}'
        self.assertEqual(shelly.parse("shelly-bandsaw/events/rpc", msg, self.P), ("shelly-bandsaw", "alive", None, None))

    def test_poll_reply_and_online(self):
        pending = {7: "shelly-bandsaw"}
        msg = b'{"id":7,"src":"shellyplugpmg3-aa","result":{"sys":{},"pm1:0":{"apower":0,"aenergy":{"total":5}}}}'
        self.assertEqual(shelly.parse("dust/rpi/rpc", msg, self.P, pending), ("shelly-bandsaw", "power", 0.0, 5.0))
        self.assertEqual(pending, {})
        self.assertIsNone(shelly.parse("dust/rpi/rpc", msg, self.P, pending))      # unknown id
        self.assertEqual(shelly.parse("shelly-bandsaw/online", b"false", self.P), ("shelly-bandsaw", "online", False, None))
        self.assertIsNone(shelly.parse("shelly-bandsaw/status/pm1:0", b"not json", self.P))
        self.assertIsNone(shelly.parse("other/status/pm1:0", b'{"apower":1}', self.P))


class TestConfig(unittest.TestCase):
    def test_shipped_config_loads(self):
        cfg = config.parse(copy.deepcopy(RAW))
        self.assertEqual(cfg.idle_gate, "bench1")
        self.assertEqual(sorted(cfg.stations), ["bench1", "bench2", "bench3"])
        self.assertEqual(cfg.hub_button["station"], "bench3")
        self.assertFalse(any(m.configured for m in cfg.machines.values()))

    def test_station_on_machine_gate_rejected(self):
        raw = copy.deepcopy(RAW)
        raw["stations"]["bench2"]["gate"] = "bandsaw"
        with self.assertRaises(config.ConfigError):
            config.parse(raw)

    def test_bad_thresholds(self):
        raw = copy.deepcopy(RAW)
        raw["machines"]["bandsaw"].update(start_w=20, stop_w=60)
        with self.assertRaises(config.ConfigError):
            config.parse(raw)

    def test_unknown_gate(self):
        raw = copy.deepcopy(RAW)
        raw["machines"]["bandsaw"]["gate"] = "nope"
        with self.assertRaises(config.ConfigError):
            config.parse(raw)


class TestStats(unittest.TestCase):
    def run_bandsaw(self, w, watts=360.0, seconds=100.0):
        w.shelly["bandsaw"].set(watts)
        w.run(seconds)
        w.shelly["bandsaw"].set(0)
        w.run(w.cfg.run_on_s + 5)

    def test_energy_from_counter_runtime_and_starts(self):
        w = World(with_stats=True)
        self.run_bandsaw(w)                               # 360 W for 100 s = 10 Wh
        res = w.stats.query(*st.range_bounds("day", w.wall()))
        self.assertAlmostEqual(res["bandsaw"]["wh"], 10.0, delta=0.3)
        self.assertAlmostEqual(res["bandsaw"]["run_s"], 100.0, delta=5.0)   # + stop detection delay
        self.assertEqual(res["bandsaw"]["starts"], 1)
        self.assertEqual(res["drill_press"], {"wh": 0.0, "run_s": 0.0, "starts": 0})
        self.assertAlmostEqual(st.Stats.total(res)["wh"], res["bandsaw"]["wh"])

    def test_persisted_and_read_by_new_process(self):
        w = World(with_stats=True)
        self.run_bandsaw(w)
        w.run(70)                                       # flush_s = 60 in the tests
        other = st.Stats(w.db_path, list(w.cfg.machines), wall=w.wall)
        res = other.query(*st.range_bounds(7, w.wall()))
        self.assertAlmostEqual(res["bandsaw"]["wh"], 10.0, delta=0.3)
        self.assertEqual(res["bandsaw"]["starts"], 1)

    def test_integration_when_plug_has_no_counter(self):
        w = World(with_stats=True, counter=False)
        self.run_bandsaw(w)
        res = w.stats.query(*st.range_bounds("day", w.wall()))
        self.assertAlmostEqual(res["bandsaw"]["wh"], 10.0, delta=0.6)

    def test_ranges_and_two_dates(self):
        w = World(with_stats=True)
        self.run_bandsaw(w)                               # day 1: 10 Wh
        w.app.stats.flush()
        w.clock.t += 3 * 86400                          # three days later
        w.app._last_poll = -1e9
        w.run(5)
        self.run_bandsaw(w, watts=720.0, seconds=50.0)    # day 4: 10 Wh
        today = w.stats.query(*st.range_bounds("day", w.wall()))
        week = w.stats.query(*st.range_bounds(7, w.wall()))
        self.assertAlmostEqual(today["bandsaw"]["wh"], 10.0, delta=0.8)
        self.assertAlmostEqual(week["bandsaw"]["wh"], 20.0, delta=1.2)
        self.assertEqual(week["bandsaw"]["starts"], 2)
        first = dt.date.fromtimestamp(EPOCH0)
        only_first = w.stats.query(*st.date_bounds(first, first))
        self.assertAlmostEqual(only_first["bandsaw"]["wh"], 10.0, delta=0.4)
        w.app.stats.flush()
        days = w.stats.daily(*st.date_bounds(first, first + dt.timedelta(days=5)))
        self.assertEqual([d for d, _ in days], [first, first + dt.timedelta(days=3)])

    def test_counter_reset_and_garbage(self):
        s = st.Stats(os.path.join(tempfile.mkdtemp(), "s.db"), ["bandsaw"], wall=lambda: EPOCH0)
        for v in (100.0, 104.0, 2.0, 3.0, 9999999.0):   # +4, reset (+2), +1, nonsense ignored
            s.on_counter("bandsaw", v)
        self.assertAlmostEqual(s.query(0, EPOCH0)["bandsaw"]["wh"], 7.0)

    def test_nothing_written_before_clock_is_set(self):
        s = st.Stats(os.path.join(tempfile.mkdtemp(), "s.db"), ["bandsaw"], wall=lambda: 1000.0)
        s.on_counter("bandsaw", 1.0)
        s.on_counter("bandsaw", 6.0)
        s.tick(1.0)
        s.flush()
        s.wall = lambda: EPOCH0                         # clock synced: nothing was lost
        self.assertAlmostEqual(s.query(0, EPOCH0)["bandsaw"]["wh"], 5.0)

    def test_screen_and_web(self):
        from dustcontrol import web
        w = World(with_stats=True)
        self.run_bandsaw(w)
        w.app.events.put(("rotate", 1))                 # the screen went dark: the first action only wakes it
        w.run(0.2)
        w.app.events.put(("rotate", -1))                # cursor to the header
        w.app.events.put(("click",))
        w.run(0.3)
        self.assertEqual(w.screen.page, "stats")
        view = w.app.stats_view(w.clock())
        self.assertEqual(view["range"], "TODAY")
        self.assertAlmostEqual(view["total_wh"], 10.0, delta=0.3)
        w.app.events.put(("rotate", 1))
        w.run(0.3)
        self.assertEqual(w.app.stats_view(w.clock())["range"], "7 DAYS")
        self.assertEqual(w.app.display.last.size, (320, 240))
        w.app.events.put(("click",))
        w.run(0.3)
        self.assertEqual(w.screen.page, "main")
        page = web.render(w.stats, w.cfg, {"r": ["day"]})
        self.assertIn("BANDSAW", page)
        self.assertIn("Total", page)
        d = dt.date.fromtimestamp(EPOCH0).isoformat()
        self.assertIn(d, web.render(w.stats, w.cfg, {"from": [d], "to": [d]}))


class TestCalibrationState(unittest.TestCase):
    def test_gate_is_known_right_after_calibration(self):
        w = World(calibrated=[])
        w.run(1.0)
        rows = {r["gate"]: r for r in w.ctl.snapshot(w.clock())["rows"]}
        self.assertEqual(rows["bandsaw"]["state"], "UNKNOWN")
        self.assertFalse(rows["bandsaw"]["calibrated"])
        self.assertIn("GATE NOT CALIBRATED", w.ctl.snapshot(w.clock())["alarms"])
        pub = w.bus.client(lambda t, p: None).publish
        pub("dust/cal/bandsaw", "1900"); pub("dust/cal/bandsaw/save", "open")
        pub("dust/cal/bandsaw", "1100"); pub("dust/cal/bandsaw/save", "closed")
        w.run(0.5)
        rows = {r["gate"]: r for r in w.ctl.snapshot(w.clock())["rows"]}
        self.assertEqual(rows["bandsaw"]["state"], "CLOSED")       # stands where "closed" was stored
        self.assertTrue(rows["bandsaw"]["calibrated"])
        self.assertFalse(rows["bench1"]["calibrated"])
        pub("dust/cal/bandsaw", "1150")                             # moved by hand: position unknown, but not "NO CAL."
        w.run(0.5)
        row = {r["gate"]: r for r in w.ctl.snapshot(w.clock())["rows"]}["bandsaw"]
        self.assertEqual((row["state"], row["calibrated"]), ("UNKNOWN", True))


class TestScreenSleep(unittest.TestCase):
    def world(self):
        w = World(with_stats=True)
        w.run(1.0)
        return w

    def test_goes_dark_when_idle_and_wakes_on_input(self):
        w = self.world()
        self.assertTrue(w.app.screen_on)
        w.run(31.0)
        self.assertFalse(w.app.screen_on)
        self.assertFalse(w.app.display.lit)
        cursor = w.app.screen.cursor
        w.app.events.put(("rotate", 1))                 # the first action only wakes
        w.run(0.2)
        self.assertTrue(w.app.screen_on and w.app.display.lit)
        self.assertEqual(w.app.screen.cursor, cursor)
        w.app.events.put(("rotate", 1))                 # the second one works
        w.run(0.2)
        self.assertEqual(w.app.screen.cursor, cursor + 1)
        w.run(29.0)
        self.assertTrue(w.app.screen_on)                # the timer counts from the last action
        w.run(2.0)
        self.assertFalse(w.app.screen_on)

    def test_click_on_dark_screen_does_not_toggle(self):
        w = self.world()
        w.app.screen.cursor = w.cfg.gate_names.index("bench2")
        w.run(31.0)
        w.app.events.put(("click",))
        w.run(0.5)
        self.assertTrue(w.app.screen_on)
        self.assertIsNone(w.ctl.station)
        w.app.events.put(("click",))
        w.run(0.5)
        self.assertEqual(w.ctl.station, "bench2")

    def test_stays_on_while_vacuum_runs_then_30s_more(self):
        w = self.world()
        w.run(31.0)
        self.assertFalse(w.app.screen_on)
        w.shelly["bandsaw"].set(432)                      # machine starts -> vacuum -> screen
        w.run(5.0)
        self.assertTrue(w.ctl.vacuum and w.app.screen_on)
        w.run(120.0)
        self.assertTrue(w.app.screen_on)                # lit the whole time it runs
        w.shelly["bandsaw"].set(0)
        w.run(40.0)                                     # vacuum run-on, then dark right away
        self.assertFalse(w.ctl.vacuum)
        self.assertFalse(w.app.screen_on)

    def test_hub_button_works_on_dark_screen(self):
        w = self.world()
        w.run(31.0)
        w.app.events.put(("button", "bench3"))
        w.run(3.0)
        self.assertEqual(w.ctl.station, "bench3")
        self.assertTrue(w.app.screen_on)

    def test_sleep_disabled(self):
        raw = copy.deepcopy(RAW)
        raw["display"]["sleep_s"] = 0
        for m in raw["machines"].values():
            m["start_w"], m["stop_w"] = 60.0, 20.0
        w = World(cfg=config.parse(raw), with_stats=True)
        w.run(300.0)
        self.assertTrue(w.app.screen_on)


class TestCalibrationFromScreen(unittest.TestCase):
    def ev(self, w, *events):
        for e in events:
            w.app.events.put(e if isinstance(e, tuple) else (e,))
            w.run(0.2)

    def rot(self, w, n):
        self.ev(w, *[("rotate", 1 if n > 0 else -1)] * abs(n))

    def test_full_calibration_with_the_knob(self):
        w = World(calibrated=[], with_stats=True)
        w.run(1.0)
        scr, bank = w.app.screen, w.esp.bank
        self.assertEqual(scr.cursor, 0)                     # first gate row
        self.ev(w, "hold")                                  # AUTO -> MANUAL
        self.assertEqual((w.ctl.mode, scr.page), ("MANUAL", "main"))
        self.ev(w, "hold")                                  # MANUAL + gate row -> calibration
        self.assertEqual((scr.page, scr.cal_gate, scr.cal_us), ("cal", "bandsaw", 1500))
        self.assertIsNone(bank.pulse["bandsaw"])              # just entering moves nothing
        self.rot(w, 2); self.ev(w, "click")                 # SAVE AS OPEN without a move: refused
        self.assertEqual(scr.cal_msg, "MOVE THE SERVO FIRST")
        self.assertIsNone(bank.cal["bandsaw"]["open"])
        self.rot(w, -2); self.ev(w, "click")                # MOVE -> move mode
        self.assertTrue(scr.cal_adjust)
        self.rot(w, 40)                                     # 40 x 10 us
        self.assertEqual((scr.cal_us, bank.pulse["bandsaw"]), (1900, 1900))
        self.ev(w, "click")                                 # end of move
        self.rot(w, 2); self.ev(w, "click")                 # SAVE AS OPEN
        self.assertEqual(bank.cal["bandsaw"]["open"], 1900)
        self.rot(w, -1); self.ev(w, "click")                # STEP: 10 -> 2
        self.rot(w, -1); self.ev(w, "click")                # MOVE
        self.rot(w, -5)
        self.assertEqual(scr.cal_us, 1890)
        self.ev(w, "click"); self.rot(w, 1); self.ev(w, "click"); self.ev(w, "click")   # STEP: 2 -> 50 -> 10
        self.rot(w, -1); self.ev(w, "click"); self.rot(w, -79); self.ev(w, "click")
        self.assertEqual(scr.cal_us, 1100)
        self.rot(w, 3); self.ev(w, "click")                 # SAVE AS CLOSED
        self.assertEqual(bank.cal["bandsaw"], {"open": 1900, "closed": 1100})
        row = {r["gate"]: r for r in w.ctl.snapshot(w.clock())["rows"]}["bandsaw"]
        self.assertEqual((row["state"], row["calibrated"], row["cal"]), ("CLOSED", True, [1900, 1100]))
        self.rot(w, 1); self.ev(w, "click")                 # TEST OPEN
        self.assertEqual(bank.state["bandsaw"], "OPEN")
        self.ev(w, "click")                                 # cursor is on TEST OPEN -> a second drive
        self.assertEqual(w.app.display.last.size, (320, 240))
        self.ev(w, "hold")                                  # exit
        self.assertEqual(scr.page, "main")
        scr.cursor = len(w.cfg.gates)                       # VACUUM row: hold returns to AUTO
        self.ev(w, "hold")
        self.assertEqual(w.ctl.mode, "AUTO")

    def test_starts_from_known_position_and_limits(self):
        w = World(with_stats=True)                          # everything calibrated, bench1 open
        w.run(1.0)
        scr = w.app.screen
        scr.cursor = w.cfg.gate_names.index("bench1")
        self.ev(w, "hold", "hold")
        self.assertEqual((scr.page, scr.cal_us), ("cal", CAL["open_us"]))      # stands open -> start from open
        self.ev(w, "click"); scr.cal_step_i = 2
        self.rot(w, 30)
        self.assertEqual(scr.cal_us, 2500)                  # limit
        w.run(700.0)                                        # a forgotten calibration screen goes dark and returns to the main one
        self.assertFalse(w.app.screen_on)
        self.assertEqual(scr.page, "main")


class TestEspLayout(unittest.TestCase):
    def test_hub_publishes_pins_from_config(self):
        w = World()
        w.run(1.0)
        layout = json.loads(w.bus.retained["dust/esp32/config"])
        self.assertEqual(layout["default"], "bench1")
        self.assertEqual(layout["gates"][0], {"name": "bandsaw", "pin": 16})
        self.assertEqual([g["name"] for g in layout["gates"]], w.cfg.gate_names)

    def test_no_pins_no_layout(self):
        raw = copy.deepcopy(RAW)
        for g in raw["gates"]:
            g.pop("pin")
        w = World(cfg=config.parse(raw))
        w.run(1.0)
        self.assertNotIn("dust/esp32/config", w.bus.retained)

    def test_bad_pins_rejected(self):
        for change in (lambda g: g[1].pop("pin"), lambda g: g[1].update(pin=16), lambda g: g[1].update(pin=34),
                       lambda g: g[1].update(pin="17"), lambda g: g[1].update(pin=12)):
            raw = copy.deepcopy(RAW)
            change(raw["gates"])
            with self.assertRaises(config.ConfigError):
                config.parse(raw)


class TestAlarmsPage(unittest.TestCase):
    def test_footer_opens_full_list(self):
        raw = copy.deepcopy(RAW)                     # null thresholds -> NO THRESHOLDS alarm for every machine
        w = World(cfg=config.parse(raw), calibrated=[], with_stats=True)
        w.run(1.0)
        alarms = w.ctl.snapshot(w.clock())["alarms"]
        self.assertGreaterEqual(len(alarms), 4)
        n = len(w.cfg.gates)
        w.app.screen.cursor = n                      # VACUUM
        w.app.events.put(("rotate", 1))              # -> footer
        w.run(0.2)
        self.assertEqual(w.app.screen.cursor, n + 1)
        self.assertFalse(w.ctl.cleaning)
        w.app.events.put(("click",))
        w.run(0.2)
        self.assertEqual(w.app.screen.page, "alarms")
        self.assertFalse(w.ctl.cleaning)             # a click on the footer toggles nothing
        self.assertEqual(w.app.display.last.size, (320, 240))
        w.app.events.put(("rotate", 1))              # fewer alarms than rows: scrolling stays put
        w.run(0.2)
        self.assertEqual(w.app.screen.alarm_top, 0)
        w.app.events.put(("click",))
        w.run(0.2)
        self.assertEqual(w.app.screen.page, "main")
        w.app.events.put(("rotate", 1))              # after the footer comes the header
        w.run(0.2)
        self.assertEqual(w.app.screen.cursor, -1)

    def test_long_list_scrolls(self):
        s = Screen()
        snap = {"alarms": ["ALARM %d" % i for i in range(14)]}
        s.page = "alarms"
        s.move(3); s.render_alarms(snap)
        self.assertEqual(s.alarm_top, 3)
        s.move(50); s.render_alarms(snap)
        self.assertEqual(s.alarm_top, 14 - Screen.ALARM_ROWS)
        s.move(-99); s.render_alarms(snap)
        self.assertEqual(s.alarm_top, 0)
        self.assertEqual(s.render_alarms({"alarms": []}).size, (320, 240))


class TestScreen(unittest.TestCase):
    def test_render(self):
        w = World()
        w.shelly["bandsaw"].set(432)
        w.run(1.0)
        img = Screen().render(w.ctl.snapshot(w.clock()))
        self.assertEqual(img.size, (320, 240))


class TestButtons(unittest.TestCase):
    """Up / down / enter buttons of the hub HAT: they go through the same paths as the knob."""

    def test_config(self):
        raw = copy.deepcopy(RAW)
        raw["buttons"] = {"enabled": True, "up": 16, "down": 20, "enter": 21}
        self.assertEqual(config.parse(raw).buttons["up"], 16)
        raw["buttons"]["down"] = 16
        with self.assertRaises(config.ConfigError):
            config.parse(raw)
        raw["buttons"] = {"enabled": False, "up": "x"}             # not used: not checked
        config.parse(raw)

    def test_up_down_move_the_cursor_and_enter_clicks(self):
        w = World(with_stats=True)
        cur = w.screen.cursor
        w.app.events.put(("nav", 1))
        w.run(0.2)
        self.assertEqual(w.screen.cursor, cur + 1)
        w.app.events.put(("nav", -1))
        w.run(0.2)
        self.assertEqual(w.screen.cursor, cur)

    def test_up_raises_the_pulse_when_calibrating(self):
        s = Screen()
        s.page, s.cal_adjust, s.cal_us, s.cal_gate = "cal", True, 1500, "sander"
        s.nav(-1)                                                     # UP
        self.assertEqual(s.cal_us, 1510)
        s.nav(1)
        self.assertEqual(s.cal_us, 1500)
        s.cal_adjust = False
        s.nav(1)                                                      # menu: down = next item
        self.assertEqual(s.cal_sel, 1)


class FakeOtaEsp:
    """The update side of the gate controller: reports its program version, records update requests."""

    def __init__(self, bus, fw):
        self.requests = []
        self.client = bus.client(self._on_message)
        self.client.subscribe("dust/esp32/ota")
        self.info(fw)

    def info(self, fw):
        data = {"mac": "34:85:18:aa:bb:cc", "channel": 6}
        if fw is not None:
            data["fw"] = fw
        self.client.publish("dust/esp32/info", json.dumps(data), True)

    def status(self, text):
        self.client.publish("dust/esp32/ota/status", json.dumps({"text": text}), True)

    def _on_message(self, topic, payload):
        self.requests.append(json.loads(payload))


class TestEspUpdate(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        for n, b in (("app.py", b"print('app v2')\r\n"), ("gates.py", b"# gates v2\n")):
            with open(os.path.join(self.repo, n), "wb") as fh:
                fh.write(b)
        self.fw = firmware.Firmware(self.repo)

    def world(self, mode="manual", esp_fw="0123456789ab"):
        cfg = make_cfg()
        cfg.firmware = {"esp32_update": mode}
        w = World(cfg=cfg, with_stats=True, firmware=self.fw)
        w.ota = FakeOtaEsp(w.bus, esp_fw)
        w.run(0.5)
        return w

    def state(self, w):
        return w.app.esp_update_state(w.clock())

    def hold_on_alarms(self, w):
        w.app.screen.page = "alarms"
        w.run(0.3)
        w.app.events.put(("hold",))
        w.run(0.3)

    def test_offered_and_installed_by_hand(self):
        w = self.world()
        self.assertEqual(self.state(w), "available")
        w.app.screen.page = "main"
        w.run(0.3)
        self.assertEqual(w.app.screen.page, "main")
        self.hold_on_alarms(w)
        self.assertEqual(len(w.ota.requests), 1)
        req = w.ota.requests[0]
        self.assertEqual(req, self.fw.manifest(8080))
        self.assertEqual([f["name"] for f in req["files"]], ["app.py", "gates.py"])
        self.assertEqual(w.app.screen.page, "alarms")        # stays there to watch it
        self.assertEqual(self.state(w), "busy")
        self.hold_on_alarms(w)                                # no second request while it runs
        self.assertEqual(len(w.ota.requests), 1)
        w.ota.status("downloading version " + req["version"])
        w.run(0.3)
        self.assertIn("DOWNLOADING", w.ctl.notice)
        w.ota.status("version %s installed, restarting" % req["version"])
        w.run(0.3)
        self.assertEqual(w.ctl.notice, "ESP32 RESTARTING WITH NEW VERSION")
        w.ota.info(req["version"])
        w.run(0.3)
        self.assertEqual(w.ctl.notice, "ESP32 UPDATED")
        self.assertIsNone(self.state(w))

    def test_not_while_the_vacuum_runs(self):
        w = self.world()
        w.app.events.put(("button", "bench2"))
        w.run(2.0)
        self.assertTrue(w.ctl.vacuum)
        self.hold_on_alarms(w)
        self.assertEqual(w.ota.requests, [])
        self.assertEqual(w.ctl.notice, "STOP THE VACUUM FIRST")

    def test_old_program_needs_usb_once(self):
        w = self.world(esp_fw=None)
        self.assertEqual(self.state(w), "usb")
        self.hold_on_alarms(w)
        self.assertEqual(w.ota.requests, [])
        self.assertEqual(w.app.screen.page, "main")           # a normal hold on the ALARMS screen: back
        snap = w.ctl.snapshot(w.clock())
        snap["esp_update"] = "usb"
        Screen().render(snap)
        Screen().render_alarms(snap)

    def test_up_to_date_and_failure(self):
        w = self.world(esp_fw=self.fw.version())
        self.assertIsNone(self.state(w))
        w.app.events.put(("mqtt", "dust/system/cmd", b'{"esp_update": true}'))
        w.run(0.3)
        self.assertEqual(w.ota.requests, [])
        self.assertEqual(w.ctl.notice, "ESP32 IS UP TO DATE")
        w.ota.info("0123456789ab")
        w.run(0.3)
        w.app.events.put(("mqtt", "dust/system/cmd", b'{"esp_update": true}'))
        w.run(0.3)
        self.assertEqual(len(w.ota.requests), 1)
        w.ota.status("update failed: app.py: checksum does not match")
        w.run(0.3)
        self.assertIn("FAILED", w.ctl.notice)
        self.assertEqual(self.state(w), "available")          # by hand it can be tried again at once

    def test_automatic_only_when_idle_and_no_retry_loop(self):
        w = self.world(mode="auto", esp_fw=None)
        w.shelly["bandsaw"].set(400)
        w.run(3.0)
        self.assertTrue(w.ctl.machines["bandsaw"].running)
        w.ota.info("0123456789ab")                            # e.g. the ESP32 restarts while a machine runs
        w.run(3.0)
        self.assertEqual(w.ota.requests, [])
        w.shelly["bandsaw"].set(0)
        while not w.ota.requests and w.clock() < 120:
            w.run(0.1)
            if not w.ota.requests:
                continue
            self.assertFalse(w.ctl.vacuum)                    # sent only once the vacuum's run-on has ended
            self.assertGreater(w.clock(), 15.0)
        self.assertEqual(len(w.ota.requests), 1)
        w.run(200.0)                                          # no answer at all
        self.assertIsNotNone(w.app._ota_failed.get(self.fw.version()))
        self.assertEqual(len(w.ota.requests), 1)              # automatic mode waits an hour before trying again
        w.run(3600.0, dt=1.0)
        self.assertEqual(len(w.ota.requests), 2)

    def test_old_retained_report_is_not_shown(self):
        w = self.world()
        w.ota.status("update failed: something long ago")
        w.run(0.3)
        self.assertNotIn("FAILED", w.ctl.notice or "")

    def test_web_serves_only_the_program_files(self):
        import urllib.error, urllib.request
        server = web.start(None, None, 0, self.fw)
        try:
            base = "http://127.0.0.1:%d" % server.server_address[1]
            body = urllib.request.urlopen(base + "/fw/app.py", timeout=5).read()
            self.assertEqual(body, b"print('app v2')\n")                # CRLF -> LF, as the version is computed
            for path in ("/fw/config.py", "/fw/../config.yaml", "/stats", "/"):
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(base + path, timeout=5)
        finally:
            server.shutdown()

    def test_esp32_console_goes_to_the_hub_log(self):
        w = self.world()
        with self.assertLogs(level="INFO") as cm:
            w.ota.client.publish("dust/esp32/log", json.dumps({"n": 7, "up": 1200, "text": "cal: drill 1500"}))
            w.ota.client.publish("dust/esp32/log", json.dumps({"n": 7, "up": 1200, "text": "old", "dump": True}))
            w.ota.client.publish("dust/esp32/log", "not json")
            w.run(0.3)
        lines = [r.getMessage() for r in cm.records if r.getMessage().startswith("esp32:")]
        self.assertEqual(lines, ["esp32: cal: drill 1500"])

    def test_config(self):
        self.assertEqual(make_cfg().firmware["esp32_update"], "manual")
        raw = copy.deepcopy(RAW)
        raw["firmware"] = {"esp32_update": "sometimes"}
        self.assertRaises(config.ConfigError, config.parse, raw)
        raw["firmware"] = {"esp32_update": "OFF"}
        self.assertEqual(config.parse(raw).firmware["esp32_update"], "off")


class TestWebPage(unittest.TestCase):
    """The page for phones: PIN, live state, commands -- through the real HTTP server."""

    def setUp(self):
        cfg = make_cfg()
        cfg.web["pin"] = "4711"
        self.tmp = tempfile.mkdtemp()
        cfg.stats["db_path"] = os.path.join(self.tmp, "stats.db")
        self.w = World(cfg=cfg)
        self.server = web.start(None, cfg, 0, None, self.w.app)
        self.base = "http://127.0.0.1:%d" % self.server.server_address[1]
        self.cookie = None

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def req(self, path, body=None):
        import urllib.error, urllib.request
        data = None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"})
        if self.cookie:
            r.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(r, timeout=5) as resp:
                ck = resp.headers.get("Set-Cookie")
                if ck:
                    self.cookie = ck.split(";")[0]
                return resp.status, json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    def send(self, cmd):
        code, _ = self.req("/api/cmd", cmd)
        self.w.run(0.5)
        return code

    def test_config_pin(self):
        raw = copy.deepcopy(RAW)
        self.assertIsNone(config.parse(raw).web["pin"])
        self.assertEqual(config.parse(raw).web["port"], 8080)
        raw["web"] = {"pin": 4711, "port": 8090}
        self.assertEqual(config.parse(raw).web, {"pin": "4711", "port": 8090})
        for bad in ("12", "abcd", "1234567890123"):
            raw["web"] = {"pin": bad}
            with self.assertRaises(config.ConfigError):
                config.parse(raw)

    def test_pin_needed_and_cookie_survives_a_restart(self):
        self.assertEqual(self.req("/api/session")[1], {"pin": True, "authed": False, "control": False})
        self.assertEqual(self.req("/api/state")[0], 403)
        self.assertEqual(self.send({"mode": "MANUAL"}), 403)
        self.assertEqual(self.req("/api/login", {"pin": "1234"})[0], 403)
        self.assertEqual(self.req("/api/login", {"pin": "4711"})[0], 200)
        self.assertTrue(self.req("/api/session")[1]["authed"])
        self.assertEqual(self.req("/api/state")[1]["mode"], "AUTO")
        other = web.Auth("4711", os.path.join(self.tmp, "web_secret"))       # same secret file after a restart
        self.assertTrue(other.ok(self.cookie))
        self.assertFalse(web.Auth("4712", os.path.join(self.tmp, "web_secret")).ok(self.cookie))   # PIN changed

    def test_wrong_pins_lock_the_login(self):
        for _ in range(web.LOGIN_TRIES):
            self.req("/api/login", {"pin": "0000"})
        code, data = self.req("/api/login", {"pin": "4711"})
        self.assertEqual(code, 403)
        self.assertIn("wait", data["error"])

    def test_commands_go_through_the_main_loop(self):
        self.req("/api/login", {"pin": "4711"})
        self.assertEqual(self.send({"mode": "MANUAL"}), 200)
        self.assertEqual(self.w.ctl.mode, "MANUAL")
        self.send({"toggle": "sander"})
        self.w.run(3.0)
        self.assertIn("sander", self.w.open_gates())
        self.assertEqual(self.req("/api/cmd", {"rm": "-rf"})[0], 400)
        rev = self.w.app.web_rev
        self.send({"cleaning": "toggle"})
        self.assertGreater(self.w.app.web_rev, rev)
        self.assertTrue(self.req("/api/state")[1]["vacuum"])

    def test_calibration_only_in_manual_and_save_after_a_move(self):
        self.req("/api/login", {"pin": "4711"})
        self.send({"cal": {"gate": "sander", "us": 1500}})
        self.assertNotIn(b"1500", [p for t, p in self.w.bus.log if t == "dust/cal/sander"])
        self.assertIn("MANUAL", self.w.ctl.notice)
        self.send({"mode": "MANUAL"})
        self.send({"cal": {"gate": "sander", "save": "open"}})
        self.assertEqual(self.w.ctl.notice, "MOVE THE SERVO FIRST")
        self.send({"cal": {"gate": "sander", "us": 9999}})
        self.assertIn((b"2500"), [p for t, p in self.w.bus.log if t == "dust/cal/sander"])     # clamped
        self.send({"cal": {"gate": "sander", "us": 1640}})
        self.send({"cal": {"gate": "sander", "save": "open"}})
        self.w.run(1.0)
        self.assertEqual(self.w.esp.bank.cal["sander"]["open"], 1640)
        self.send({"cal": {"gate": "nope", "us": 1500}})
        self.assertFalse([t for t, p in self.w.bus.log if t.startswith("dust/cal/nope")])

    def test_view_only_without_a_pin(self):
        cfg = make_cfg()
        w = World(cfg=cfg)
        server = web.start(None, cfg, 0, None, w.app)
        try:
            self.base, self.cookie = "http://127.0.0.1:%d" % server.server_address[1], None
            self.assertEqual(self.req("/api/session")[1]["control"], False)
            self.assertEqual(self.req("/api/state")[1]["mode"], "AUTO")
            self.assertEqual(self.req("/api/login", {"pin": ""})[0], 403)
            self.assertEqual(self.req("/api/cmd", {"mode": "MANUAL"})[0], 403)
        finally:
            server.shutdown()
            server.server_close()

    def test_page_is_served(self):
        import urllib.request
        page = urllib.request.urlopen(self.base + "/", timeout=5).read()
        self.assertIn(b"DUST CONTROL 3000", page)


if __name__ == "__main__":
    unittest.main()
