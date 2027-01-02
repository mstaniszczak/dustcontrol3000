"""Wires the logic to MQTT, the screen and the encoder.  `App` does not know paho -- it gets a "bus" with
publish/subscribe, so the same classes run in the tests on a fake bus."""
import json
import logging
import queue
import time

from . import shelly
from .controller import Controller
from .vacuum import Vacuum

log = logging.getLogger("dust")

T_TARGET = "dust/gates/target"
T_STATE = "dust/gates/state"
T_ESP_ONLINE = "dust/esp32/online"
T_ESP_CONFIG = "dust/esp32/config"   # gate and pin layout from config.yaml (retained); the ESP32 stores it
T_BUTTON = "dust/button/"            # + station (bench) name; sent by the ESP32 when a remote is pressed
T_STATUS = "dust/system/status"
T_CMD = "dust/system/cmd"            # {"mode":"AUTO"} | {"toggle":"bandsaw"} | {"station":"bench2"} | {"cleaning":"toggle"}
                                     # | {"esp_update": true}
T_ESP_INFO = "dust/esp32/info"       # {"mac": .., "channel": .., "fw": ".."} from the ESP32 (retained)
T_OTA = "dust/esp32/ota"             # update request for the ESP32: where to fetch which files (firmware.py)
T_OTA_STATUS = "dust/esp32/ota/status"   # {"text": ".."} progress / result reported by the ESP32
T_ESP_LOG = "dust/esp32/log"         # {"n": .., "up": .., "text": ".."} console lines of the ESP32 -> the hub's log
OTA_BUSY_S = 180                     # an update counts as running this long after the request (or until it reports)
OTA_AUTO_RETRY_S = 3600              # automatic mode: after a failure, try the same version again only after this
WEB_CAL_S = 600                      # after a calibration command from the web page: no automatic ESP32 update for this long
CAL_MIN_US, CAL_MAX_US = 500, 2500


class App:
    def __init__(self, cfg, bus, display=None, screen=None, clock=time.monotonic, stats=None, firmware=None,
                 fw_port=0):
        self.cfg, self.bus, self.display, self.screen, self.clock = cfg, bus, display, screen, clock
        self.stats = stats
        # ESP32 program updates over Wi-Fi
        self.firmware, self.fw_port = firmware, fw_port
        self.ota_mode = cfg.firmware.get("esp32_update", "manual")
        self.esp_info = False             # dust/esp32/info seen
        self.esp_fw = None                # version the ESP32 runs; None with an info = old program (USB needed once)
        self._ota = None                  # (version, time) of the update request in progress
        self._ota_failed = {}             # version -> time of a failed attempt (automatic mode waits before retrying)
        self._stats_view = None           # (key, time, data) -- cache for the statistics screen
        self.events = queue.Queue()
        self.ctl = Controller(cfg, clock())
        self.vacuum = Vacuum(cfg.vacuum, self.publish)
        self.prefix_to_machine = {m.shelly: name for name, m in cfg.machines.items()}
        self.pending = {}                 # Shelly.GetStatus request id -> prefix
        self._req = 0
        self._last_poll = -1e9
        self._last_target = None
        self._last_status = None
        self._last_frame = None
        self.mqtt_ok = False
        # Screen sleep: after sleep_s without encoder / button activity, unless the vacuum is running.
        self.sleep_s = float((cfg.display or {}).get("sleep_s", 30) or 0)     # 0 = never sleep
        self._last_activity = clock()
        self.screen_on = True
        # The web page: the main loop writes the state here, the web server's threads only read it.
        self.web_state = None             # dict, replaced (never changed in place) when anything changes
        self.web_rev = 0                  # +1 on every change; the page's live stream waits for it
        self._web_key = None
        self._web_moved = set()           # gates moved by a calibration command since their last test / save
        self._web_cal_until = -1e9

    # ------------------------------------------------------------ bus
    def publish(self, topic, payload, retain=False):
        self.bus.publish(topic, payload, retain)

    def on_connect(self):
        """Called by the bus after every connection to the broker."""
        self.mqtt_ok = True
        for topic in shelly.subscriptions(self.prefix_to_machine) + [T_STATE, T_ESP_ONLINE, T_BUTTON + "#", T_CMD,
                                                                     T_ESP_INFO, T_OTA_STATUS, T_ESP_LOG]:
            self.bus.subscribe(topic)
        layout = self.cfg.esp_layout
        if layout is not None:
            self.publish(T_ESP_CONFIG, json.dumps(layout, sort_keys=True), True)
        self._last_target = None          # after a reconnect send the target and status again
        self._last_status = None
        self.vacuum.set(self.ctl.vacuum, force=True)

    def on_disconnect(self):
        self.mqtt_ok = False

    def on_message(self, topic, payload):
        """Called from the MQTT thread -- only queues the message."""
        self.events.put(("mqtt", topic, payload))

    # ------------------------------------------------------------ event handling
    def _handle_mqtt(self, topic, payload, now):
        text = payload.decode("utf-8", "replace") if isinstance(payload, (bytes, bytearray)) else str(payload)
        if topic == T_ESP_ONLINE:
            self.ctl.on_esp_online(text.strip() == "1", now)
        elif topic == T_STATE:
            try:
                data = json.loads(text)
                self.ctl.on_gate_state(data.get("gates", {}), data.get("settled", False), now, data.get("uncal"),
                                       data.get("cal"))
            except (ValueError, AttributeError):
                log.warning("unreadable gate state: %r", text[:80])
        elif topic.startswith(T_BUTTON):
            self.ctl.on_button(topic[len(T_BUTTON):], now)
        elif topic == T_ESP_INFO:
            self._on_esp_info(text, now)
        elif topic == T_OTA_STATUS:
            self._on_ota_status(text, now)
        elif topic == T_ESP_LOG:
            self._on_esp_log(text)
        elif topic == T_CMD:
            self._handle_cmd(text, now)
        else:
            res = shelly.parse(topic, payload, self.prefix_to_machine, self.pending)
            if res is None:
                return
            prefix, kind, value, energy = res
            machine = self.prefix_to_machine.get(prefix)
            if machine is None:
                return
            if self.stats is not None and energy is not None:
                self.stats.on_counter(machine, energy)
            if kind == "power":
                self.ctl.on_shelly_online(machine, True, now)
                self.ctl.on_power(machine, value, now)
                if self.stats is not None:
                    self.stats.on_power(machine, value, now)
            elif kind == "online":
                self.ctl.on_shelly_online(machine, value, now)
            else:
                self.ctl.on_alive(machine, now)

    def _handle_cmd(self, text, now):
        try:
            cmd = json.loads(text)
        except ValueError:
            return
        if not isinstance(cmd, dict):
            return
        self._apply_cmd(cmd, now)

    def _apply_cmd(self, cmd, now):
        """A command from MQTT (dust/system/cmd) or from the web page -- the same actions as the knob."""
        if isinstance(cmd.get("cal"), dict):
            self._cal_cmd(cmd["cal"], now)
        if "mode" in cmd:
            self.ctl.set_mode(str(cmd["mode"]).upper(), now)
        if "toggle" in cmd:
            self.ctl.manual_toggle(str(cmd["toggle"]), now)
        if "station" in cmd:
            self.ctl.on_button(str(cmd["station"]), now)
        if cmd.get("cleaning") == "toggle":
            self.ctl.toggle_cleaning(now)
        if cmd.get("esp_update"):
            self.start_esp_update(now, manual=True)

    def _cal_cmd(self, c, now):
        """Calibration from the web page: {"gate": g, "us": 1540} | {"gate": g, "save": "open"} |
        {"gate": g, "test": "closed"}.  Only in MANUAL mode, as on the screen."""
        gate = str(c.get("gate"))
        if gate not in self.cfg.gate_names:
            return
        if self.ctl.mode != "MANUAL":
            self.ctl._say("CALIBRATE IN MANUAL MODE", now, 5)
            return
        self._web_cal_until = now + WEB_CAL_S
        topic = "dust/cal/%s" % gate
        if "us" in c:
            try:
                us = max(CAL_MIN_US, min(CAL_MAX_US, int(c["us"])))
            except (TypeError, ValueError):
                return
            self.publish(topic, str(us))
            self._web_moved.add(gate)
            log.info("web: calibration %s %d us", gate, us)
        elif c.get("save") in ("open", "closed"):
            if gate not in self._web_moved:   # the ESP32 stores ITS last pulse: without a move it could differ
                self.ctl._say("MOVE THE SERVO FIRST", now, 5)
                return
            self.publish(topic + "/save", c["save"])
            self.ctl._say("SAVED AS %s" % c["save"].upper(), now, 5)
            log.info("web: calibration %s saved as %s", gate, c["save"])
        elif c.get("test") in ("open", "closed"):
            self.publish(topic + "/test", c["test"])
            self._web_moved.discard(gate)
            log.info("web: calibration %s test %s", gate, c["test"])

    def web_command(self, cmd):
        """Called from a web server thread -- only queues the command for the main loop."""
        self.events.put(("web", cmd))

    # ------------------------------------------------------------ ESP32 program updates over Wi-Fi
    def _on_esp_info(self, text, now):
        try:
            data = json.loads(text)
        except ValueError:
            return
        if not isinstance(data, dict):
            return
        self.esp_info, self.esp_fw = True, data.get("fw")
        repo = self.firmware.version() if self.firmware is not None else None
        log.info("ESP32 program version %s (hub has %s)", self.esp_fw or "old, without Wi-Fi updates", repo)
        if self._ota is not None and self.esp_fw == self._ota[0]:
            self._ota = None
            self.ctl._say("ESP32 UPDATED", now, 6)

    def _on_ota_status(self, text, now):
        try:
            msg = str(json.loads(text).get("text", ""))
        except (ValueError, AttributeError):
            msg = text
        log.info("ESP32 update: %s", msg)
        if self._ota is None or now - self._ota[1] > OTA_BUSY_S:
            return                        # an old (retained) report, not about an update we asked for
        low = msg.lower()
        if "failed" in low or "refused" in low or low.startswith("already"):
            self._ota_failed[self._ota[0]] = now
            self._ota = None
            self.ctl._say(("ESP32: " + msg).upper()[:36], now, 10)
        elif "installed" in low:
            self.ctl._say("ESP32 RESTARTING WITH NEW VERSION", now, 8)
        else:
            self.ctl._say(("ESP32: " + msg).upper()[:36], now, 6)

    def esp_update_state(self, now):
        """None (nothing to do / unknown), "available", "busy", or "usb" (the ESP32 runs a program that cannot
        update itself yet: flash it by USB once)."""
        if self.firmware is None or self.ota_mode == "off" or not self.esp_info or not self.ctl.esp_online:
            return None
        if self._ota is not None:
            if now - self._ota[1] < OTA_BUSY_S:
                return "busy"
            self._ota_failed[self._ota[0]] = now
            self._ota = None
            self.ctl._say("ESP32 UPDATE: NO ANSWER", now, 10)
        repo = self.firmware.version()
        if repo is None:
            return None
        if self.esp_fw is None:
            return "usb"
        return "available" if self.esp_fw != repo else None

    def start_esp_update(self, now, manual=False):
        state = self.esp_update_state(now)
        if state != "available":
            if manual:
                self.ctl._say({"busy": "ESP32 UPDATE ALREADY RUNNING", "usb": "ESP32: FLASH BY USB ONCE FIRST"}.get(
                    state, "ESP32 IS UP TO DATE" if self.esp_info else "NO ANSWER FROM ESP32"), now, 6)
            return False
        if self.ctl.vacuum:
            if manual:
                self.ctl._say("STOP THE VACUUM FIRST", now, 6)
            return False
        man = self.firmware.manifest(self.fw_port)
        if man is None:
            return False
        self.publish(T_OTA, json.dumps(man, sort_keys=True))
        self._ota = (man["version"], now)
        log.info("ESP32 update to version %s requested (%s)", man["version"], "by hand" if manual else "automatic")
        self.ctl._say("ESP32 UPDATE STARTED", now, 6)
        return True

    def _on_esp_log(self, text):
        """The ESP32's console, line by line, into the hub's log (journalctl -u dust-control)."""
        try:
            data = json.loads(text)
            line, dump = str(data["text"]), bool(data.get("dump"))
        except (ValueError, KeyError, TypeError):
            return
        if not dump:                      # lines resent on request are for tools/esp_log.py, already logged once
            log.info("esp32: %s", line[:300])

    def _auto_update(self, now, state):
        if self.ota_mode != "auto" or state != "available" or not self.mqtt_ok:
            return
        if self.ctl.vacuum or self.ctl.mode != "AUTO" or any(m.running for m in self.ctl.machines.values()):
            return                        # only while the shop is idle
        if self.screen is not None and self.screen.page == "cal" or now < self._web_cal_until:
            return
        failed = self._ota_failed.get(self.firmware.version())
        if failed is not None and now - failed < OTA_AUTO_RETRY_S:
            return
        self.start_esp_update(now)

    def _handle_ui(self, ev, now):
        was_dark = not self.screen_on
        self._last_activity = now
        if ev[0] == "button":             # the hub button always works, even with the screen dark
            log.info("ui: hub button -> %s", ev[1])
            self.ctl.on_button(ev[1], now)
            return
        if self.screen is None:
            return
        if was_dark:                      # the first encoder action only wakes the screen
            log.info("ui: %s -> screen wake-up", ev[0])
            return
        rows = [g.label for g in self.cfg.gates] + ["VACUUM", "ALARMS"]
        def where():
            c = self.screen.cursor
            return "header" if c < 0 else rows[min(c, len(rows) - 1)]
        if ev[0] in ("rotate", "nav"):
            (self.screen.move if ev[0] == "rotate" else self.screen.nav)(ev[1])
            log.info("ui: %s %+d -> %s", ev[0], ev[1], where() if self.screen.page == "main" else self.screen.page + " page")
        elif ev[0] == "click":
            log.info("ui: click on %s (%s, page %s)", where(), self.ctl.mode, self.screen.page)
            self.screen.click(self.ctl, now)
        elif ev[0] == "hold":
            log.info("ui: hold (%s, page %s)", self.ctl.mode, self.screen.page)
            self.screen.hold(self.ctl, now)
        for topic, payload in self.screen.take_outbox():          # calibration commands from the CALIBRATE screen
            log.info("ui: calibration %s %s", topic, payload)
            self.publish(topic, payload)
        for action in self.screen.take_actions():
            if action == "esp_update":
                self.start_esp_update(now, manual=True)

    # ------------------------------------------------------------ one loop pass
    def step(self):
        now = self.clock()
        while True:
            try:
                ev = self.events.get_nowait()
            except queue.Empty:
                break
            if ev[0] == "mqtt":
                self._handle_mqtt(ev[1], ev[2], now)
            elif ev[0] == "web":
                log.info("web: %s", json.dumps(ev[1], sort_keys=True)[:120])
                self._apply_cmd(ev[1], now)
            else:
                self._handle_ui(ev, now)

        if self.mqtt_ok and now - self._last_poll >= self.cfg.shelly_poll_s:
            self._last_poll = now
            if len(self.pending) > 64:    # plugs not answering: don't collect old requests forever
                self.pending.clear()
            for prefix in self.prefix_to_machine:
                self._req += 1
                self.pending[self._req] = prefix
                topic, payload = shelly.poll_request(prefix, self._req)
                self.publish(topic, payload)

        self.ctl.tick(now)
        if self.stats is not None:
            for name, m in self.ctl.machines.items():
                self.stats.on_running(name, bool(m.cfg.configured and m.running), now)
            self.stats.tick(now)

        target = sorted(self.ctl.target)
        if self.mqtt_ok and target != self._last_target:
            self._last_target = target
            self.publish(T_TARGET, json.dumps({"open": target}), True)
            log.info("gate target: %s", ", ".join(target))
        if self.mqtt_ok:
            self.vacuum.set(self.ctl.vacuum)

        snap = self.ctl.snapshot(now)
        snap["esp_update"] = self.esp_update_state(now)
        self._auto_update(now, snap["esp_update"])
        status = json.dumps({k: snap[k] for k in ("mode", "target", "vacuum", "cleaning", "station", "alarms")}, sort_keys=True)
        if self.mqtt_ok and status != self._last_status:
            self._last_status = status
            self.publish(T_STATUS, status, True)
            if snap["alarms"]:
                log.info("alarms: %s", "; ".join(snap["alarms"]))

        self._update_web_state(snap)
        self._update_backlight(now)
        if self.display is not None and self.screen is not None:
            if self.screen.page == "stats" and self.stats is not None:
                view = self.stats_view(now)
                key = ("stats", json.dumps(view, sort_keys=True))
                if key != self._last_frame:
                    self._last_frame = key
                    self.display.show(self.screen.render_stats(view))
            elif self.screen.page == "cal":
                key = ("cal", self.screen.cal_key(), json.dumps(snap, sort_keys=True, default=str))
                if key != self._last_frame:
                    self._last_frame = key
                    self.display.show(self.screen.render_cal(snap))
            elif self.screen.page == "alarms":
                key = ("alarms", tuple(snap["alarms"]), self.screen.alarm_top)
                if key != self._last_frame:
                    self._last_frame = key
                    self.display.show(self.screen.render_alarms(snap))
            else:
                self.screen.page = "main"
                key = (json.dumps(snap, sort_keys=True, default=str), self.screen.cursor, self.mqtt_ok)
                if key != self._last_frame:
                    self._last_frame = key
                    self.display.show(self.screen.render(snap, self.mqtt_ok))

    def _update_web_state(self, snap):
        ws = dict(snap, mqtt_ok=self.mqtt_ok, esp_fw=self.esp_fw,
                  hub_fw=self.firmware.version() if self.firmware is not None else None,
                  stats=self.stats is not None)
        key = json.dumps(ws, sort_keys=True, default=str)
        if key != self._web_key:
            self._web_key = key
            self.web_state = ws
            self.web_rev += 1

    def _update_backlight(self, now):
        """The screen is lit while the vacuum runs, or for sleep_s after the last encoder / button action."""
        idle = now - self._last_activity
        on = self.sleep_s <= 0 or self.ctl.vacuum or idle < self.sleep_s
        if self.screen is not None and self.screen.page == "cal" and idle < 600:
            on = True                     # calibrating: you walk over to look at the gate, so wait (up to 10 min)
        if on == self.screen_on:
            return
        self.screen_on = on
        if not on and self.screen is not None:
            self.screen.page = "main"     # always wake up on the main screen
        if self.display is not None and hasattr(self.display, "set_backlight"):
            self.display.set_backlight(on)
        log.info("screen %s", "on" if on else "off (idle)")

    def stats_view(self, now, max_age=15.0):
        """Statistics screen data for the selected range; the database is queried at most every max_age seconds."""
        from . import stats as st
        idx = self.screen.range_i % len(st.RANGES)
        cached = self._stats_view
        if cached is not None and cached[0] == idx and now - cached[1] < max_age:
            return cached[2]
        label, kind = st.RANGES[idx]
        t0, t1 = st.range_bounds(kind, self.stats.wall())
        res = self.stats.query(t0, t1)
        price = self.cfg.stats.get("price_per_kwh")
        rows = [{"label": m.label, "wh": res[name]["wh"], "run_s": res[name]["run_s"]}
                for name, m in self.cfg.machines.items()]
        tot = st.Stats.total(res)
        view = {"range": label, "rows": rows, "total_wh": tot["wh"], "total_run_s": tot["run_s"],
                "cost": None if not price else tot["wh"] / 1000.0 * float(price),
                "currency": self.cfg.stats.get("currency", "")}
        self._stats_view = (idx, now, view)
        return view

    def run(self, period=0.1):
        try:
            while True:
                t0 = time.monotonic()
                self.step()
                time.sleep(max(0.0, period - (time.monotonic() - t0)))
        finally:
            if self.stats is not None:
                self.stats.flush()        # keep the last minutes when the service stops


class PahoBus:
    """Bus on paho-mqtt (works with 1.x and 2.x)."""

    def __init__(self, mqtt_cfg):
        import paho.mqtt.client as mqtt
        cid = mqtt_cfg.get("client_id", "dust-rpi")
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        except AttributeError:
            self.client = mqtt.Client(client_id=cid)
        if mqtt_cfg.get("user"):
            self.client.username_pw_set(mqtt_cfg["user"], mqtt_cfg.get("password"))
        self.host, self.port = mqtt_cfg.get("host", "127.0.0.1"), int(mqtt_cfg.get("port", 1883))
        self.app = None

    def attach(self, app):
        self.app = app
        self.client.on_connect = lambda *a: app.on_connect()
        self.client.on_disconnect = lambda *a: app.on_disconnect()
        self.client.on_message = lambda c, u, msg: app.on_message(msg.topic, msg.payload)

    def start(self):
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        self.client.connect_async(self.host, self.port, keepalive=30)
        self.client.loop_start()

    def publish(self, topic, payload, retain=False):
        self.client.publish(topic, payload, qos=0, retain=retain)

    def subscribe(self, topic):
        self.client.subscribe(topic)
