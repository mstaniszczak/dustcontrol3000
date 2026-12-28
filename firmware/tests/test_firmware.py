"""Firmware tests on a PC: the gate controller and the remote run against fake MicroPython modules.

Run:  python3 -m unittest discover -s firmware/tests -v      (from the repository root)

Covers the remote <-> controller radio protocol (channel search, acknowledgements, repeats, power-by-button),
the MQTT heartbeat, PWM handling, calibration jog / save / release, the gate layout sent by the hub, and program
updates over Wi-Fi (download from the hub's real web server, checks, trial start, automatic rollback, the loader).
"""
import copy
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CTRL = os.path.join(HERE, "..", "gate-controller")
REMOTE = os.path.join(HERE, "..", "remote")

# ---------------------------------------------------------------- fake MicroPython
NOW = [0]
time.ticks_ms = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
time.sleep_ms = lambda ms: None
import traceback  # noqa: E402
sys.print_exception = lambda exc, file=None: traceback.print_exception(exc, file=file or sys.stdout)   # MicroPython's

AIR = {"hub_channel": 6, "hub_mac": bytes.fromhex("348518aabbcc"), "rx": [], "drop_ack": 0, "sends": 0}


class Pin:
    IN, OUT, PULL_UP = 0, 1, 2

    def __init__(self, n, *a, value=1, **k):
        self.n, self.v = n, value

    def value(self, v=None):
        if v is None:
            return self.v
        self.v = v


class RTC:
    mem = b""

    def memory(self, v=None):
        if v is None:
            return RTC.mem
        RTC.mem = bytes(v)


class Reset(Exception):
    pass


def _reset():
    raise Reset()


class PWM:
    log = []

    def __init__(self, pin, freq=None, duty_u16=None):
        PWM.log.append(("new", pin.n, freq, duty_u16))

    def duty_u16(self, d):
        PWM.log.append(("duty", d))

    def deinit(self):
        PWM.log.append(("deinit",))


machine = types.ModuleType("machine")
machine.Pin, machine.RTC, machine.PWM = Pin, RTC, PWM
machine.DEEPSLEEP_RESET = 4
machine.reset_cause = lambda: 1
machine.WDT = lambda timeout: None
machine.reset = _reset


class WLAN:
    PM_NONE = 0
    cur = 1

    def __init__(self, i):
        pass

    def active(self, v=None):
        return True

    def disconnect(self):
        pass

    def isconnected(self):
        return True

    def ifconfig(self):
        return ("192.168.1.60",)

    def config(self, *a, **k):
        if "channel" in k:
            WLAN.cur = k["channel"]
        if a and a[0] == "channel":
            return AIR["hub_channel"]
        if a and a[0] == "mac":
            return AIR["hub_mac"]


network = types.ModuleType("network")
network.WLAN, network.STA_IF = WLAN, 0


class ESPNow:
    def active(self, v):
        pass

    def add_peer(self, mac):
        pass

    def send(self, mac, msg, sync=True):
        AIR["sends"] += 1
        if WLAN.cur != AIR["hub_channel"]:
            return mac == b"\xff" * 6          # a broadcast always "succeeds", unicast gets no ACK
        AIR["rx"].append((b"\x11" * 6, bytes(msg)))
        if mac != b"\xff" * 6 and AIR["drop_ack"] > 0:
            AIR["drop_ack"] -= 1
            return False                       # delivered, but the acknowledgement was lost
        return True


espnow = types.ModuleType("espnow")
espnow.ESPNow = ESPNow
esp32 = types.ModuleType("esp32")
esp32.wake_on_gpio = lambda p, l: None
esp32.WAKEUP_ALL_LOW = 0
umqtt = types.ModuleType("umqtt")
umqtt_simple = types.ModuleType("umqtt.simple")
umqtt_simple.MQTTClient = object
for _name, _mod in (("machine", machine), ("network", network), ("espnow", espnow), ("esp32", esp32),
                    ("umqtt", umqtt), ("umqtt.simple", umqtt_simple)):
    sys.modules[_name] = _mod
sys.path.insert(0, CTRL)
import gates  # noqa: E402  (the real firmware gates.py)


def cfg_from(path, **over):
    cfg = types.ModuleType("config")
    exec(open(path, encoding="utf-8").read(), cfg.__dict__)
    cfg.__dict__.update(over)
    return cfg


def load(name, path, cfg):
    sys.modules["config"] = cfg
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def controller(**over):
    cfg = cfg_from(os.path.join(CTRL, "config.example.py"), **over)
    return cfg, load("ctrl_app", os.path.join(CTRL, "app.py"), cfg)


class InTempDir(unittest.TestCase):
    """Every test runs in an empty folder (the firmware writes cal.json, gates.json, channel.txt)."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)
        NOW[0] = 0
        PWM.log = []

    def tearDown(self):
        os.chdir(self._cwd)
        shutil.rmtree(self._tmp, ignore_errors=True)


class RemoteProtocol(InTempDir):
    def setUp(self):
        super().setUp()
        AIR.update(rx=[], drop_ack=0, sends=0, hub_channel=6)
        RTC.mem = b""
        WLAN.cur = 1
        self.hcfg, self.hub = controller()
        self.app = self.hub.App.__new__(self.hub.App)
        self.app.remote_last, self.app.remote_last_t = None, 0
        self.out = []
        self.app.publish_button = lambda st: self.out.append(st if isinstance(st, str) else st.decode())

    def remote(self, **over):
        cfg = cfg_from(os.path.join(REMOTE, "config.example.py"), **over)
        self.pm = load("remote_main", os.path.join(REMOTE, "main.py"), cfg)
        return self.pm.Remote()

    def deliver(self):
        for mac, msg in AIR["rx"]:
            p = self.hub.parse_remote(msg)
            if p is not None:
                self.app.on_remote(mac, p[0], p[1])
        AIR["rx"] = []

    def test_unicast_finds_channel_and_remembers_it(self):
        r = self.remote(STATION="bench2", HUB_MAC="34:85:18:aa:bb:cc")
        self.assertTrue(r.press())
        self.deliver()
        self.assertEqual(self.out, ["bench2"])
        self.assertEqual(RTC.mem, bytes([6]))
        first = AIR["sends"]
        self.assertEqual(first, 5 * 2 + 1)                 # channels 1..5 twice each, then a hit
        self.assertTrue(r.press())
        self.deliver()
        self.assertEqual(AIR["sends"] - first, 1)          # the second time straight on the right channel
        self.assertEqual(self.out, ["bench2", "bench2"])   # two presses = two events

    def test_lost_ack_is_not_a_double_press(self):
        r = self.remote(STATION="bench3", HUB_MAC="34:85:18:aa:bb:cc")
        RTC.mem = bytes([6])
        AIR["drop_ack"] = 1
        self.assertTrue(r.press())
        self.deliver()
        self.assertEqual(self.out, ["bench3"])

    def test_channel_change_is_followed(self):
        r = self.remote(STATION="bench1", HUB_MAC="34:85:18:aa:bb:cc")
        RTC.mem = bytes([6])
        AIR["hub_channel"] = 11
        self.assertTrue(r.press())
        self.deliver()
        self.assertEqual(self.out, ["bench1"])
        self.assertEqual(RTC.mem, bytes([11]))

    def test_controller_absent(self):
        r = self.remote(HUB_MAC="34:85:18:aa:bb:cc")
        AIR["hub_channel"] = 99
        self.assertFalse(r.press())
        self.assertEqual(AIR["sends"], 26)

    def test_broadcast_without_hub_mac(self):
        r = self.remote(STATION="bench2", HUB_MAC=None)
        self.assertTrue(r.press())
        self.deliver()
        self.assertEqual(self.out, ["bench2"])
        self.assertEqual(AIR["sends"], 13)

    def test_old_packets_and_mac_mapping(self):
        self.app.on_remote(b"\x22" * 6, *self.hub.parse_remote(b"DC3K:press"))
        self.assertEqual(self.out, ["bench1"])
        self.app.on_remote(b"\x22" * 6, *self.hub.parse_remote(b"DC3K:bench2"))
        self.assertEqual(self.out[-1], "bench2")
        self.assertIsNone(self.hub.parse_remote(b"XXXX:bench2"))
        self.hcfg.REMOTE_STATION_BY_MAC = {b"\x33" * 6: "bench3"}
        self.app.on_remote(b"\x33" * 6, b"bench1", b"00ff")
        self.assertEqual(self.out[-1], "bench3")

    def test_power_by_button_sends_once_and_survives_power_loss(self):
        class Done(Exception):
            pass

        def idle():
            raise Done()

        r = self.remote(STATION="bench2", HUB_MAC="34:85:18:aa:bb:cc", POWER_BY_BUTTON=True)
        r.idle = idle
        self.assertRaises(Done, r.run)
        self.deliver()
        self.assertEqual(self.out, ["bench2"])
        first = AIR["sends"]
        self.assertEqual(first, 11)                        # first time: channel search
        RTC.mem = b""                                      # button released = no power, RTC memory empty
        WLAN.cur = 1
        r2 = self.remote(STATION="bench2", HUB_MAC="34:85:18:aa:bb:cc", POWER_BY_BUTTON=True)
        r2.idle = idle
        self.assertRaises(Done, r2.run)
        self.deliver()
        self.assertEqual(AIR["sends"] - first, 1)          # channel from the file: one packet, right away
        self.assertEqual(self.out, ["bench2", "bench2"])

    def test_helpers(self):
        self.remote()
        self.assertEqual(self.pm.parse_mac("34-85-18-AA-BB-CC"), bytes.fromhex("348518aabbcc"))
        self.assertRaises(ValueError, self.pm.parse_mac, "34:85")
        self.assertEqual(self.pm.channel_order((1, 2, 3), 3), [3, 1, 2])
        self.assertTrue(self.pm.make_payload("bench1").startswith(b"DC3K:bench1:"))
        self.assertEqual(self.hub.mac_text(bytes.fromhex("348518aabbcc")), "34:85:18:aa:bb:cc")


class Controller(InTempDir):
    def test_heartbeat_drops_a_dead_link(self):
        cfg, hub = controller()

        class Sock:
            closed = False

            def close(self):
                Sock.closed = True

        class Client:
            def __init__(self):
                self.sent, self.sock, self.alive, self.app = [], Sock(), True, None

            def check_msg(self):
                if self.alive:
                    for t, m in [x for x in self.sent if x[0] == hub.T_HB]:
                        self.app.on_message(t, m)
                self.sent = []

            def ping(self):
                pass

            def publish(self, t, m, retain=False):
                self.sent.append((t, m))

        a = hub.App.__new__(hub.App)
        c = Client()
        c.app = a
        a.client, a.connected, a.dirty = c, True, False
        a.last_ping = a.last_rx = 0
        a.pending_target, a.pending_cal = None, []
        for t in range(0, 120000, 20):
            NOW[0] = t
            a.mqtt_service()
        self.assertTrue(a.connected and not Sock.closed)    # a healthy link stays up
        c.alive = False
        t0 = NOW[0]
        while a.connected and NOW[0] < t0 + 60000:
            NOW[0] += 20
            a.mqtt_service()
        self.assertFalse(a.connected)
        self.assertTrue(Sock.closed)
        self.assertTrue(20000 < NOW[0] - t0 <= 46000)

    def test_pwm_holds_the_line_low_instead_of_deinit(self):
        cfg, hub = controller()
        hw = hub.Hardware(cfg.GATES)
        hw.set_pulse("bandsaw", 1500)
        hw.detach("bandsaw")
        hw.set_pulse("bandsaw", 1000)
        hw.detach("bandsaw")
        hw.detach("drill_press")                         # never moved: nothing to do
        self.assertEqual(PWM.log, [("new", 16, 50, 4915), ("duty", 0), ("duty", 3276), ("duty", 0)])

    def test_calibration_jog_save_and_release(self):
        cfg, hub = controller()

        class HW:
            def __init__(self):
                self.log = []

            def set_pulse(self, n, us):
                self.log.append(("pulse", n, us))

            def detach(self, n):
                self.log.append(("detach", n))

            def sleep_ms(self, ms):
                pass

        a = hub.App.__new__(hub.App)
        a.hw, a.jog_release, a.connected, a.dirty = HW(), None, False, False
        a.bank = gates.GateBank(a.hw, cfg.GATES, cfg.GATE_ORDER, cfg.DEFAULT_GATE, on_change=lambda: None)
        a.handle_cal(["bandsaw"], "1500")
        self.assertEqual(a.jog_release, ("bandsaw", 1500))
        a.handle_cal(["bandsaw", "save"], "open")
        a.handle_cal(["bandsaw"], "1100")
        a.handle_cal(["bandsaw", "save"], "closed")
        self.assertEqual(a.bank.state["bandsaw"], "CLOSED")
        rep = a.bank.report()
        self.assertNotIn("bandsaw", rep["uncal"])
        self.assertIn("bench1", rep["uncal"])
        self.assertEqual(json.load(open("cal.json"))["bandsaw"], {"open": 1500, "closed": 1100})

        def tick():                                      # the release step of the main loop
            if a.jog_release is not None and time.ticks_diff(time.ticks_ms(), a.jog_release[1]) >= 0:
                a.bank.release(a.jog_release[0])
                a.jog_release = None

        NOW[0] = 1100
        tick()
        self.assertNotIn(("detach", "bandsaw"), a.hw.log)
        NOW[0] = 1600
        tick()
        self.assertEqual(a.hw.log[-1], ("detach", "bandsaw"))
        self.assertIsNone(a.jog_release)
        self.assertEqual(a.bank.pulse["bandsaw"], 1100)

    def test_gate_layout_from_the_hub(self):
        cfg, hub = controller()

        def boot():
            a = hub.App()
            a.client = types.SimpleNamespace(publish=lambda *x, **k: None, disconnect=lambda: None)
            return a

        a = boot()
        self.assertEqual([g["pin"] for g in a.layout["gates"]], [16, 17, 18, 19, 21])
        self.assertEqual(a.bank.default, "bench1")
        same = json.dumps({"gates": [{"name": n, "pin": cfg.GATES[n]["pin"]} for n in cfg.GATE_ORDER],
                           "default": "bench1"})
        a.handle_layout(same.encode())
        self.assertFalse(os.path.exists("gates.json"))   # same layout: nothing happens
        for bad in (b'{', b'{"gates": [], "default": "x"}', b'{"gates":[{"name":"a","pin":34}],"default":"a"}',
                    b'{"gates":[{"name":"a","pin":16},{"name":"b","pin":16}],"default":"a"}',
                    b'{"gates":[{"name":"a","pin":16}],"default":"zz"}'):
            a.handle_layout(bad)
            self.assertFalse(os.path.exists("gates.json"))
        new = {"gates": [{"name": "bandsaw", "pin": 25}, {"name": "lathe", "pin": 26}, {"name": "bench1", "pin": 21}],
               "default": "bench1"}
        self.assertRaises(Reset, a.handle_layout, json.dumps(new).encode())
        b = boot()
        self.assertEqual(b.layout, new)
        self.assertEqual(b.bank.order, ["bandsaw", "lathe", "bench1"])
        self.assertEqual(b.hw.pins["lathe"].n, 26)
        b.handle_layout(json.dumps(new).encode())         # same layout after the restart: no reboot loop


# ---------------------------------------------------------------- program updates over Wi-Fi
HUB = os.path.join(HERE, "..", "..", "hub")
if HUB not in sys.path:
    sys.path.insert(0, HUB)
import ota  # noqa: E402  (the real firmware ota.py)
from dustcontrol import firmware as hub_fw, web as hub_web  # noqa: E402  (the hub side)

OLD = {"app.py": b"print('old app')\n", "gates.py": b"# old gates\n"}
NEW = {"app.py": b"print('new app')\r\n# more\r\n", "gates.py": b"# new gates\n"}     # CRLF: as checked out on Windows


def write(folder, files):
    os.makedirs(folder, exist_ok=True)
    for n, b in files.items():
        with open(os.path.join(folder, n), "wb") as fh:
            fh.write(b)


def read(name):
    with open(name, "rb") as fh:
        return fh.read()


class HubServer:
    """The hub's real web server with a "repository" holding the NEW program."""

    def __init__(self, files=NEW):
        self.repo = tempfile.mkdtemp()
        write(self.repo, files)
        self.fw = hub_fw.Firmware(self.repo)
        self.server = hub_web.start(None, None, 0, self.fw)
        self.port = self.server.server_address[1]

    def manifest(self):
        return self.fw.manifest(self.port)

    def close(self):
        self.server.shutdown()
        shutil.rmtree(self.repo, ignore_errors=True)


class Ota(InTempDir):
    def setUp(self):
        super().setUp()
        write(".", OLD)
        self.hub = HubServer()

    def tearDown(self):
        self.hub.close()
        super().tearDown()

    def test_same_version_on_hub_and_esp_whatever_the_line_endings(self):
        write("x", {k: v.replace(b"\r", b"") for k, v in NEW.items()})
        os.chdir("x")
        self.assertEqual(ota.version(), self.hub.fw.version())
        write(".", NEW)                                   # CRLF copy flashed from Windows: same version
        self.assertEqual(ota.version(), self.hub.fw.version())
        os.chdir("..")
        self.assertNotEqual(ota.version(), self.hub.fw.version())

    def test_install_trial_confirm(self):
        old_v = ota.version()
        m = self.hub.manifest()
        self.assertIsNone(ota.install("127.0.0.1", self.hub.port, m["files"]))
        self.assertEqual(read("app.py"), NEW["app.py"].replace(b"\r", b""))
        self.assertEqual(read("app.py.bak"), OLD["app.py"])
        self.assertEqual(ota.version(), m["version"])
        st = ota.read_state()
        self.assertTrue(st["pending"])
        self.assertEqual(st["prev"], old_v)
        self.assertFalse(any(f.endswith(".new") for f in os.listdir(".")))
        self.assertIsNone(ota.boot_check())               # first start of the new version
        self.assertTrue(ota.confirm())                    # it reached the broker
        for _ in range(6):                                # later starts never roll back
            self.assertIsNone(ota.boot_check())
        self.assertEqual(ota.version(), m["version"])
        self.assertFalse(ota.confirm())

    def test_unconfirmed_version_is_rolled_back(self):
        m = self.hub.manifest()
        ota.install("127.0.0.1", self.hub.port, m["files"])
        for _ in range(ota.TRIAL_BOOTS):
            self.assertIsNone(ota.boot_check())
        note = ota.boot_check()
        self.assertIn("back to version", note)
        self.assertEqual(read("app.py"), OLD["app.py"])
        self.assertEqual(read("gates.py"), OLD["gates.py"])
        self.assertFalse(ota.pending())
        self.assertEqual(ota.boot_check(), note)          # the note is reported once (after the next start)
        self.assertIsNone(ota.boot_check())

    def test_bad_downloads_change_nothing(self):
        m = self.hub.manifest()
        cases = []
        f = copy.deepcopy(m["files"]); f[1]["sha256"] = "0" * 64; cases.append((f, "checksum"))
        f = copy.deepcopy(m["files"]); f[0]["size"] += 5; cases.append((f, "expected"))
        f = copy.deepcopy(m["files"]); f[0]["size"] -= 5; cases.append((f, "longer than announced"))
        f = copy.deepcopy(m["files"]); f[0]["name"] = "config.py"; cases.append((f, "may not be updated"))
        f = copy.deepcopy(m["files"]); f.append(dict(f[0])); cases.append((f, "bad file list"))
        cases.append(("nonsense", "bad file list"))
        for files, why in cases:
            err = ota.install("127.0.0.1", self.hub.port, files)
            self.assertIn(why, err)
            self.assertEqual(read("app.py"), OLD["app.py"])
            self.assertEqual(sorted(os.listdir(".")), ["app.py", "gates.py"], why)
        self.hub.server.shutdown()
        self.hub.server.server_close()
        self.assertIn("network error", ota.install("127.0.0.1", self.hub.port, m["files"]))
        self.assertEqual(sorted(os.listdir(".")), ["app.py", "gates.py"])

    def test_controller_updates_itself_from_the_hub(self):
        cfg, hub = controller(MQTT_HOST="127.0.0.1")
        a = hub.App()
        sent = []
        a.client = types.SimpleNamespace(publish=lambda t, m, retain=False: sent.append((t, m)),
                                         disconnect=lambda: None)
        a.connected = True
        a.handle_ota(json.dumps(dict(self.hub.manifest(), version=a.fw)).encode())
        self.assertIn("already running", sent[-1][1])
        self.assertRaises(Reset, a.handle_ota, json.dumps(self.hub.manifest()).encode())
        texts = [json.loads(m)["text"] for t, m in sent if t == hub.T_OTA_STATUS]
        self.assertTrue(texts[-2].startswith("downloading") and texts[-1].endswith("restarting"))
        self.assertEqual(ota.version(), self.hub.fw.version())
        self.assertTrue(ota.pending())
        a.handle_ota(b"{bad")
        self.assertIn("unreadable", sent[-1][1])

    def test_loader_rolls_back_a_crashing_version(self):
        ota.install("127.0.0.1", self.hub.port, self.hub.manifest()["files"])
        crash = types.ModuleType("app")

        def boom(watchdog, note):
            raise RuntimeError("bug in the new version")
        crash.main = boom
        sys.modules["app"] = crash
        sleep, time.sleep = time.sleep, lambda s: None
        try:
            with open(os.path.join(CTRL, "main.py"), encoding="utf-8") as fh:
                code = fh.read()
            self.assertRaises(Reset, exec, code, {"__name__": "__main__"})
        finally:
            time.sleep = sleep
            del sys.modules["app"]
        self.assertEqual(read("app.py"), OLD["app.py"])
        self.assertIn("stopped with RuntimeError", ota.boot_check())



# ---------------------------------------------------------------- console over Wi-Fi
class ConsoleOverWifi(InTempDir):
    def app(self):
        cfg, hub = controller()
        a = hub.App()
        sent = []
        a.client = types.SimpleNamespace(publish=lambda t, m, retain=False: sent.append((t, m)),
                                         disconnect=lambda: None)
        a.connected = True
        logs = lambda: [json.loads(m) for t, m in sent if t == hub.T_LOG]
        return hub, a, sent, logs

    def test_prints_go_to_the_log_topic_in_order_and_only_once(self):
        hub, a, sent, logs = self.app()
        print_before = [x[2] for x in hub.log.lines]
        self.assertTrue(print_before[0].startswith("program version"))
        self.assertIn("start:", print_before[0])
        a.send_log()
        first = logs()
        self.assertEqual([d["text"] for d in first], print_before)
        self.assertEqual([d["n"] for d in first], list(range(1, len(first) + 1)))
        a.send_log()
        self.assertEqual(len(logs()), len(first))          # nothing twice
        hub.print("cal:", "drill", 1500)
        a.publish_button("bench2")
        a.send_log()
        self.assertEqual([d["text"] for d in logs()[len(first):]], ["cal: drill 1500", "button: bench2 "])

    def test_buffer_is_bounded_and_sent_in_portions(self):
        hub, a, sent, logs = self.app()
        for i in range(200):
            hub.print("line %d" % i, "x" * (400 if i == 199 else 0))
        self.assertEqual(len(hub.log.lines), hub.LOG_KEEP)
        self.assertEqual(len(hub.log.lines[-1][2]), hub.LOG_LINE_MAX)
        a.send_log()
        self.assertEqual(len(logs()), hub.LOG_SEND_MAX)
        for _ in range(20):
            a.send_log()
        self.assertEqual(len(logs()), hub.LOG_KEEP)        # the older lines were dropped, the kept ones all sent
        self.assertEqual(logs()[-1]["text"][:8], "line 199")

    def test_dump_on_request_and_restart_command(self):
        hub, a, sent, logs = self.app()
        a.send_log()
        n = len(logs())
        a.on_message(hub.T_CMD, b'{"log": "dump"}')
        a.handle_cmd(a.pending_cmd)
        dumped = logs()[n:]
        self.assertEqual(len(dumped), n)
        self.assertTrue(all(d["dump"] for d in dumped))
        a.handle_cmd(b"nonsense")
        a.handle_cmd(b"[1, 2]")
        self.assertRaises(Reset, a.handle_cmd, b'{"restart": true}')
        self.assertIn("restart requested over MQTT", [d["text"] for d in logs()])   # flushed before the reset
        self.assertIn((hub.T_ONLINE, b"0"), sent)

    def test_a_crash_is_reported_after_the_restart(self):
        cfg, hub = controller()

        class Boom(hub.App):
            def run(self):
                raise ZeroDivisionError("bad luck")
        hub.App, real = Boom, hub.App
        self.assertRaises(ZeroDivisionError, hub.main)
        self.assertTrue(os.path.exists(hub.CRASH_FILE))
        hub.App = real
        a = hub.App()
        texts = [x[2] for x in hub.log.lines]
        self.assertTrue(any(t.startswith("previous run: version") for t in texts))
        self.assertTrue(any("ZeroDivisionError" in t for t in texts))
        self.assertFalse(os.path.exists(hub.CRASH_FILE))   # reported once
        hub.print_exception(ValueError("x"), "cal error: ")
        self.assertTrue(hub.log.lines[-1][2].startswith("cal error: "))


if __name__ == "__main__":
    unittest.main(verbosity=2)
