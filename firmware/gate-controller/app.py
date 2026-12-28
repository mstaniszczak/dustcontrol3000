# Dust Control 3000 -- gate controller for the ESP32 (MicroPython >= 1.21): the program.
# main.py (the loader) starts it; it can be replaced over Wi-Fi from the hub (ota.py).
#
# MQTT topics:
#   dust/gates/target   <- {"open": ["bandsaw"]}          target from the Raspberry Pi (retained)
#   dust/gates/state    -> {"gates": {...}, "target": [...], "settled": true}   (retained)
#   dust/esp32/online   -> "1" / "0" (Last Will, retained)
#   dust/esp32/info     -> {"mac": "34:85:..", "channel": 6}   address for the remotes and Wi-Fi channel (retained)
#   dust/esp32/config   <- {"gates": [{"name": "bandsaw", "pin": 16}, ..], "default": "bench1"}   (retained, from the hub)
#                           gate and pin list from config.yaml.  Different from the current one -> saved to
#                           gates.json and restart.  Without it GATES / GATE_ORDER / DEFAULT_GATE from config.py apply.
#   dust/esp32/hb       <-> token every 10 s that the controller sends to itself.  If it does not come back within
#                           35 s the connection is dead (e.g. after a Wi-Fi drop) and it reconnects.
#   dust/button/<bench> -> "press"                         wired button or ESP-NOW remote of that bench
#   dust/cal/<gate>          <- number in us               calibration: drive the servo straight to this pulse
#   dust/cal/<gate>/save     <- "open" | "closed"          store the current pulse as that position (cal.json)
#   dust/cal/<gate>/test     <- "open" | "closed"          drive to the stored position
#   dust/esp32/ota      <- {"port": 8080, "version": "..", "files": [{"name": "app.py", "size": .., "sha256": ..}, ..]}
#                           update from the hub: the files are fetched from http://<MQTT_HOST>:<port>/fw/<name>
#   dust/esp32/ota/status -> {"text": "..", "fw": ".."}   progress / result of an update (retained)
#   dust/esp32/log      -> {"n": 12, "up": 5321, "text": ".."}   everything the program prints, line by line, so the
#                           console can be read over Wi-Fi (hub/tools/esp_log.py).  The last LOG_KEEP lines are kept
#                           in memory and sent once connected; "dump": true marks lines resent on request.
#   dust/esp32/cmd      <- {"log": "dump"}  resend the kept lines  |  {"restart": true}  restart the controller
# A crash of the program is written to crash.txt and sent to the log after the restart.
import json
import sys
import time

import machine
import network
from umqtt.simple import MQTTClient

import config
import ota
from gates import GateBank

T_TARGET = b"dust/gates/target"
T_STATE = b"dust/gates/state"
T_ONLINE = b"dust/esp32/online"
T_INFO = b"dust/esp32/info"
T_CONFIG = b"dust/esp32/config"   # gate layout from the hub's config.yaml: {"gates": [{"name":..,"pin":..}], "default": ..}
T_HB = b"dust/esp32/hb"           # sent to ourselves through the broker: proof that the link works both ways
RX_TIMEOUT_MS = 35000             # this long without traffic = the connection is dead, reconnect
T_BUTTON = b"dust/button/"
T_CAL = b"dust/cal/"
T_OTA = b"dust/esp32/ota"
T_OTA_STATUS = b"dust/esp32/ota/status"
CAL_FILE = "cal.json"
LAYOUT_FILE = "gates.json"        # last gate layout sent by the hub
SERVO_PINS = (4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33)   # same list as in hub/dustcontrol/config.py
T_LOG = b"dust/esp32/log"
T_CMD = b"dust/esp32/cmd"
LOG_KEEP = 60                     # console lines kept in memory for the log topic
LOG_LINE_MAX = 300                # longer lines are cut
LOG_SEND_MAX = 10                 # lines published per pass of the main loop
CRASH_FILE = "crash.txt"


# ---------------------------------------------------------------- console over Wi-Fi
class Log:
    """The last console lines, numbered, so they can go to MQTT."""

    def __init__(self, keep=LOG_KEEP):
        self.keep = keep
        self.lines = []                 # (n, uptime ms, text)
        self.n = 0
        self.sent = 0                   # number of the last line published

    def add(self, text):
        for line in text.split("\n"):
            if not line:
                continue
            self.n += 1
            self.lines.append((self.n, time.ticks_ms(), line[:LOG_LINE_MAX]))
        if len(self.lines) > self.keep:
            del self.lines[:len(self.lines) - self.keep]

    def unsent(self, limit=LOG_SEND_MAX):
        return [x for x in self.lines if x[0] > self.sent][:limit]


log = Log()
_print = print


def print(*args, sep=" ", end="\n"):   # noqa: A001 -- every print of this program also goes to the log topic
    _print(*args, sep=sep, end=end)
    log.add(sep.join(str(a) for a in args))


def print_exception(exc, prefix=""):
    """Traceback to the console and to the log."""
    try:
        import io
        buf = io.StringIO()
        sys.print_exception(exc, buf)
        text = buf.getvalue()
    except Exception:
        text = "%s: %s" % (type(exc).__name__, exc)
    for line in text.split("\n"):
        if line:
            print(prefix + line)


def save_crash(exc, fw):
    """The program is about to stop: keep the traceback for the next start."""
    try:
        with open(CRASH_FILE, "w") as fh:
            fh.write("version %s stopped:\n" % fw)
            sys.print_exception(exc, fh)
    except Exception:
        pass


def report_crash():
    """After a restart: put the saved traceback of the previous run into the log."""
    try:
        with open(CRASH_FILE) as fh:
            text = fh.read(2000)
    except OSError:
        return
    for line in text.split("\n"):
        if line:
            print("previous run: " + line)
    try:
        import os
        os.remove(CRASH_FILE)
    except OSError:
        pass


RESET_CAUSES = {"PWRON_RESET": "power on", "HARD_RESET": "reset button / USB", "WDT_RESET": "watchdog (program hung)",
                "DEEPSLEEP_RESET": "deep sleep", "SOFT_RESET": "restart by the program"}


def reset_cause():
    try:
        cause = machine.reset_cause()
    except (AttributeError, OSError):
        return "?"
    for name, text in RESET_CAUSES.items():
        if getattr(machine, name, None) == cause:
            return text
    return str(cause)


def check_layout(data):
    """Validate a layout from the hub.  Returns {"gates": [{"name", "pin"}, ..], "default": name} or None."""
    try:
        gates = [{"name": str(g["name"]), "pin": int(g["pin"])} for g in data["gates"]]
        default = str(data["default"])
    except (KeyError, TypeError, ValueError):
        return None
    names = [g["name"] for g in gates]
    pins = [g["pin"] for g in gates]
    if not gates or len(set(names)) != len(names) or len(set(pins)) != len(pins) or default not in names:
        return None
    if any(p not in SERVO_PINS for p in pins):
        return None
    return {"gates": gates, "default": default}


def load_layout():
    try:
        with open(LAYOUT_FILE) as fh:
            return check_layout(json.load(fh))
    except (OSError, ValueError):
        return None


def config_layout():
    """Layout written in config.py (used when the hub gives no pins)."""
    return {"gates": [{"name": n, "pin": config.GATES[n]["pin"]} for n in config.GATE_ORDER],
            "default": config.DEFAULT_GATE}


REMOTE_MAGIC = b"DC3K"            # a remote sends b"DC3K:<bench>[:<token>]", e.g. b"DC3K:bench2:a3f1"
JOG_HOLD_MS = 1500                # calibration: the servo holds a pulse this long, then the signal is cut
REMOTE_REPEAT_MS = 3000           # same token from the same remote within this time = a repeated packet


def parse_remote(msg):
    """b"DC3K:bench2:a3f1" -> (b"bench2", b"a3f1");  b"DC3K:press" -> (b"press", None);  foreign packet -> None."""
    msg = bytes(msg)
    if not msg.startswith(REMOTE_MAGIC):
        return None
    parts = msg.split(b":")
    station = parts[1].strip() if len(parts) > 1 else b""
    token = parts[2].strip() if len(parts) > 2 else None
    return station, token


def mac_text(mac):
    return ":".join("%02x" % b for b in mac)


class Hardware:
    """Servos on 50 Hz PWM.  Pulses are sent only while moving; otherwise the line is held low."""

    def __init__(self, gates):
        self.pins = {name: machine.Pin(g["pin"], machine.Pin.OUT, value=0) for name, g in gates.items()}
        self.pwm = {}

    PERIOD_US = 20000                   # 50 Hz

    def set_pulse(self, name, us):
        # duty_u16, not duty_ns: in MicroPython 1.26+ the PWM constructor with duty_ns fails with
        # "PWM is inactive" (it checks the duty before it has a timer).
        duty = us * 65535 // self.PERIOD_US
        pwm = self.pwm.get(name)
        if pwm is None:
            pwm = machine.PWM(self.pins[name], freq=50, duty_u16=duty)
            self.pwm[name] = pwm
        else:
            pwm.duty_u16(duty)

    def detach(self, name):
        # Duty 0 instead of deinit(): the signal line stays ACTIVELY driven low.  After deinit() the pin floated,
        # the wire picked up noise, and the servo read it as long pulses and ran to its end stop
        # (symptom: a gate opened again by itself right after closing).
        pwm = self.pwm.get(name)
        if pwm is not None:
            pwm.duty_u16(0)

    def sleep_ms(self, ms):
        time.sleep_ms(ms)
        feed()


wdt = None


def feed():
    if wdt is not None:
        wdt.feed()


def load_cal():
    try:
        with open(CAL_FILE) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_cal(bank):
    with open(CAL_FILE, "w") as fh:
        json.dump(bank.cal, fh)


def wifi_connect(wlan):
    if wlan.isconnected():
        return True
    wlan.active(True)
    try:
        wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
    except OSError:
        pass
    t0 = time.ticks_ms()
    while not wlan.isconnected() and time.ticks_diff(time.ticks_ms(), t0) < 15000:
        time.sleep_ms(200)
        feed()
    if wlan.isconnected():
        try:
            wlan.config(pm=wlan.PM_NONE)    # no power saving: otherwise ESP-NOW reception loses packets
        except (AttributeError, OSError, ValueError):
            pass
    return wlan.isconnected()


class App:
    def __init__(self, ota_note=None):
        self.fw = ota.version()         # fingerprint of app.py + gates.py, reported to the hub in dust/esp32/info
        self.ota_note = ota_note        # e.g. "update failed (..), back to version .." -- sent once connected
        self.pending_ota = None
        self.pending_cmd = None
        print("program version", self.fw, "| start:", reset_cause())
        report_crash()
        self.layout, source = load_layout(), LAYOUT_FILE + " (from the hub)"
        if self.layout is None:
            self.layout, source = config_layout(), "config.py"
        print("gates from", source + ":", ", ".join("%s=%d" % (g["name"], g["pin"]) for g in self.layout["gates"]))
        gates = {}
        for g in self.layout["gates"]:
            old = config.GATES.get(g["name"], {})
            gates[g["name"]] = {"pin": g["pin"], "open_us": old.get("open_us"), "closed_us": old.get("closed_us")}
        self.pending_layout = None
        self.hw = Hardware(gates)
        self.bank = GateBank(self.hw, gates, [g["name"] for g in self.layout["gates"]], self.layout["default"],
                             step_us=config.STEP_US, step_ms=config.STEP_MS, hold_ms=config.HOLD_MS,
                             boot_move_ms=config.BOOT_MOVE_MS, pulse_min=config.PULSE_MIN_US,
                             pulse_max=config.PULSE_MAX_US, on_change=self.mark_dirty)
        self.bank.apply_cal(load_cal())
        self.wlan = network.WLAN(network.STA_IF)
        self.client = None
        self.connected = False
        self.dirty = True
        self.pending_target = None
        self.pending_cal = []
        self.last_rx = time.ticks_ms()
        self.last_ping = time.ticks_ms()
        self.button = None
        self.button_last = 1
        self.button_t = time.ticks_ms()
        if config.BUTTON_PIN is not None:
            self.button = machine.Pin(config.BUTTON_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
        self.espnow = None
        self.jog_release = None         # (gate, time) -- when to cut the signal after a manual pulse
        self.remote_last = None         # (mac, token) of the last remote packet
        self.remote_last_t = 0

    # ------------------------------------------------------------ MQTT
    def mark_dirty(self):
        self.dirty = True
        self.publish_state()            # state goes out live, also during a sequence of moves

    def publish_state(self):
        if not self.connected:
            return
        try:
            self.client.publish(T_STATE, json.dumps(self.bank.report()), retain=True)
            self.dirty = False
        except OSError:
            self.connected = False

    def on_message(self, topic, msg):
        self.last_rx = time.ticks_ms()
        if topic == T_HB:
            return
        if topic == T_CONFIG:
            self.pending_layout = bytes(msg)
            return
        if topic == T_OTA:
            self.pending_ota = bytes(msg)
            return
        if topic == T_CMD:
            self.pending_cmd = bytes(msg)
            return
        if topic == T_TARGET:
            try:
                data = json.loads(msg)
                names = data.get("open", []) if isinstance(data, dict) else []
                self.pending_target = [str(n) for n in names]
            except ValueError:
                pass
        elif topic.startswith(T_CAL):
            parts = topic[len(T_CAL):].decode().split("/")
            self.pending_cal.append((parts, msg.decode().strip()))

    def mqtt_connect(self):
        try:
            c = MQTTClient(config.MQTT_CLIENT_ID, config.MQTT_HOST, port=config.MQTT_PORT,
                           user=config.MQTT_USER, password=config.MQTT_PASS, keepalive=30)
            c.set_last_will(T_ONLINE, b"0", retain=True)
            c.set_callback(self.on_message)
            c.connect()
            c.subscribe(T_TARGET)
            c.subscribe(T_CAL + b"#")
            c.subscribe(T_HB)
            c.subscribe(T_CONFIG)
            c.subscribe(T_OTA)
            c.subscribe(T_CMD)
            c.publish(T_ONLINE, b"1", retain=True)
            c.publish(T_INFO, json.dumps(self.info()), retain=True)
            self.client, self.connected = c, True
            self.last_ping = self.last_rx = time.ticks_ms()
            self.publish_state()
            print("MQTT: connected to", config.MQTT_HOST)
            if ota.confirm():           # a new version on trial reached the broker: it stays
                self.ota_status("updated, running version %s" % self.fw)
            if self.ota_note:
                self.ota_status(self.ota_note)
                self.ota_note = None
        except Exception as exc:        # OSError (network) or MQTTException (e.g. wrong password)
            print("MQTT: connect failed:", repr(exc))
            self.connected = False

    def info(self):
        try:
            channel = self.wlan.config("channel")
        except (OSError, ValueError):
            channel = None
        return {"mac": mac_text(self.wlan.config("mac")), "channel": channel, "fw": self.fw}

    def mqtt_service(self):
        if not self.connected:
            return
        try:
            self.client.check_msg()
            now = time.ticks_ms()
            if time.ticks_diff(now, self.last_ping) > 10000:
                self.client.ping()
                self.client.publish(T_HB, b"1")
                self.last_ping = now
            if time.ticks_diff(now, self.last_rx) > RX_TIMEOUT_MS:
                # The socket looks open but the broker is silent: the connection died without an error (Wi-Fi
                # drop, router or broker restart).  Without this the controller would hang forever.
                print("MQTT: no traffic for %d s, reconnecting" % (RX_TIMEOUT_MS // 1000))
                self.drop()
                return
            if self.dirty:
                self.publish_state()
            self.send_log()
        except OSError:
            self.drop()

    def send_log(self, dump=False):
        """Publish console lines not sent yet (dump: all kept lines again).  Never prints: no loops."""
        for n, t, text in (log.lines if dump else log.unsent()):
            msg = {"n": n, "up": t, "text": text}
            if dump:
                msg["dump"] = True
            self.client.publish(T_LOG, json.dumps(msg))
            if not dump:
                log.sent = n

    def handle_cmd(self, msg):
        try:
            cmd = json.loads(msg)
        except ValueError:
            return
        if not isinstance(cmd, dict):
            return
        if cmd.get("log") == "dump" and self.connected:
            try:
                self.send_log(dump=True)
            except OSError:
                self.drop()
        if cmd.get("restart"):
            print("restart requested over MQTT")
            self.restart()

    def restart(self):
        for name in self.hw.pins:
            self.hw.detach(name)
        if self.connected:
            try:
                self.send_log()
                self.client.publish(T_ONLINE, b"0", retain=True)
                self.client.disconnect()
            except Exception:
                pass
        time.sleep_ms(300)
        machine.reset()

    def drop(self):
        self.connected = False
        try:
            self.client.sock.close()
        except Exception:
            pass

    def publish_button(self, station):
        if isinstance(station, str):
            station = station.encode()
        print("button:", station.decode(), "" if self.connected else "(not sent: no MQTT)")
        if self.connected:
            try:
                self.client.publish(T_BUTTON + station, b"press")
            except OSError:
                self.connected = False

    # ------------------------------------------------------------ local inputs
    def espnow_start(self):
        if not config.ESPNOW:
            return
        try:
            import espnow
            self.espnow = espnow.ESPNow()
            self.espnow.active(True)
        except (ImportError, OSError):
            self.espnow = None

    def poll_inputs(self):
        if self.button is not None:
            v = self.button.value()
            now = time.ticks_ms()
            if v != self.button_last and time.ticks_diff(now, self.button_t) > 60:
                self.button_last, self.button_t = v, now
                if v == 0:
                    self.publish_button(config.BUTTON_STATION)
        if self.espnow is not None:
            try:
                mac, msg = self.espnow.recv(0)
            except OSError:
                mac, msg = None, None
            parsed = parse_remote(msg) if msg else None
            if parsed is not None and (not config.REMOTE_MACS or mac in config.REMOTE_MACS):
                self.on_remote(bytes(mac), parsed[0], parsed[1])

    def on_remote(self, mac, station, token):
        now = time.ticks_ms()
        if token is not None:
            key = (mac, token)
            if key == self.remote_last and time.ticks_diff(now, self.remote_last_t) < REMOTE_REPEAT_MS:
                return                  # the remote resent because it got no acknowledgement
            self.remote_last, self.remote_last_t = key, now
        if mac in config.REMOTE_STATION_BY_MAC:
            station = config.REMOTE_STATION_BY_MAC[mac]
        elif station in (b"", b"press"):
            station = config.REMOTE_DEFAULT_STATION
        self.publish_button(station)

    # ------------------------------------------------------------ calibration
    def handle_cal(self, parts, value):
        name = parts[0]
        if name not in self.bank.cal:
            return
        if len(parts) == 1:
            try:
                self.bank.jog(name, int(float(value)))
            except ValueError:
                return
            # A servo that cannot reach its target (blocked, wrong range) would pull full current forever and
            # could burn out.  After JOG_HOLD_MS the signal is cut; storing the position still works.
            self.jog_release = (name, time.ticks_add(time.ticks_ms(), JOG_HOLD_MS))
        elif parts[1] == "save" and self.bank.save_end(name, value):
            save_cal(self.bank)
            self.mark_dirty()
        elif parts[1] == "test" and value in ("open", "closed"):
            self.jog_release = None
            self.bank._move(name, value)
            self.bank.settled = False
            self.mark_dirty()

    # ------------------------------------------------------------ gate layout from the hub
    def handle_layout(self, msg):
        try:
            lay = check_layout(json.loads(msg))
        except ValueError:
            lay = None
        if lay is None:
            print("config: gate list from the hub rejected (names / pins)")
            return
        if lay == self.layout:
            return
        try:
            with open(LAYOUT_FILE, "w") as fh:
                json.dump(lay, fh)
        except OSError as exc:
            print("config: cannot save", LAYOUT_FILE, repr(exc))
            return
        if load_layout() != lay:        # without this a bad write would restart in a loop
            print("config: saved layout does not read back, keeping the current one")
            return
        print("config: new gate layout from the hub, restarting")
        self.restart()

    # ------------------------------------------------------------ program update from the hub
    def ota_status(self, text):
        print("OTA:", text)
        if self.connected:
            try:
                self.client.publish(T_OTA_STATUS, json.dumps({"text": text, "fw": self.fw}), retain=True)
            except OSError:
                self.connected = False

    def handle_ota(self, msg):
        try:
            req = json.loads(msg)
            port, files, ver = int(req["port"]), req["files"], str(req.get("version", "?"))
        except (ValueError, KeyError, TypeError):
            self.ota_status("update refused: unreadable request")
            return
        if ver == self.fw:
            self.ota_status("already running version %s" % ver)
            return
        self.ota_status("downloading version %s" % ver)
        for name in self.hw.pins:       # servos stay still and unpowered while flash is written
            self.hw.detach(name)
        err = ota.install(config.MQTT_HOST, port, files, feed)
        if err:
            self.ota_status("update failed: %s" % err)
            return
        self.ota_status("version %s installed, restarting" % ver)
        self.restart()

    # ------------------------------------------------------------ main loop
    def run(self):
        print("WiFi:", "connected" if wifi_connect(self.wlan) else "NOT connected", self.wlan.ifconfig()[0])
        print("ESP32", self.info())     # MAC address to put in the remotes (HUB_MAC)
        self.espnow_start()
        self.mqtt_connect()
        self.bank.home()
        retry_t = time.ticks_ms()
        while True:
            feed()
            if not self.connected and time.ticks_diff(time.ticks_ms(), retry_t) > 5000:
                retry_t = time.ticks_ms()
                if wifi_connect(self.wlan):
                    self.mqtt_connect()
            self.mqtt_service()
            self.poll_inputs()
            while self.pending_cal:
                parts, value = self.pending_cal.pop(0)
                print("cal:", "/".join(parts), value)
                try:
                    self.handle_cal(parts, value)
                except Exception as exc:    # an error in one command must not stop the controller
                    print_exception(exc, "cal error: ")
            if self.pending_layout is not None:
                msg, self.pending_layout = self.pending_layout, None
                self.handle_layout(msg)
            if self.pending_ota is not None:
                msg, self.pending_ota = self.pending_ota, None
                self.handle_ota(msg)
            if self.pending_cmd is not None:
                msg, self.pending_cmd = self.pending_cmd, None
                self.handle_cmd(msg)
            if self.jog_release is not None and time.ticks_diff(time.ticks_ms(), self.jog_release[1]) >= 0:
                self.bank.release(self.jog_release[0])
                self.jog_release = None
            if self.pending_target is not None:
                names, self.pending_target = self.pending_target, None
                if self.bank.normalize(names) != self.bank.target or not self.bank.settled:
                    print("target: open", ", ".join(self.bank.normalize(names)))
                    self.bank.set_target(names)
            time.sleep_ms(20)


def main(watchdog=None, ota_note=None):
    """Started by main.py.  `watchdog`: a WDT the loader already started (a new version on trial)."""
    global wdt
    if watchdog is not None:
        wdt = watchdog
    elif config.USE_WDT:
        wdt = machine.WDT(timeout=60000)
    fw = "?"
    try:
        fw = ota.version()
        App(ota_note).run()
    except Exception as exc:            # the loader restarts the board; the traceback is reported after that
        save_crash(exc, fw)
        raise


if __name__ == "__main__":
    main()
