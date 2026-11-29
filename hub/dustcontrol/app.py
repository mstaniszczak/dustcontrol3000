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


class App:
    def __init__(self, cfg, bus, display=None, screen=None, clock=time.monotonic, stats=None):
        self.cfg, self.bus, self.display, self.screen, self.clock = cfg, bus, display, screen, clock
        self.stats = stats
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

    # ------------------------------------------------------------ bus
    def publish(self, topic, payload, retain=False):
        self.bus.publish(topic, payload, retain)

    def on_connect(self):
        """Called by the bus after every connection to the broker."""
        self.mqtt_ok = True
        for topic in shelly.subscriptions(self.prefix_to_machine) + [T_STATE, T_ESP_ONLINE, T_BUTTON + "#", T_CMD]:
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
        if "mode" in cmd:
            self.ctl.set_mode(str(cmd["mode"]).upper(), now)
        if "toggle" in cmd:
            self.ctl.manual_toggle(str(cmd["toggle"]), now)
        if "station" in cmd:
            self.ctl.on_button(str(cmd["station"]), now)
        if cmd.get("cleaning") == "toggle":
            self.ctl.toggle_cleaning(now)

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
        if ev[0] == "rotate":
            self.screen.move(ev[1])
            log.info("ui: rotate %+d -> %s", ev[1], where() if self.screen.page == "main" else self.screen.page + " page")
        elif ev[0] == "click":
            log.info("ui: click on %s (%s, page %s)", where(), self.ctl.mode, self.screen.page)
            self.screen.click(self.ctl, now)
        elif ev[0] == "hold":
            log.info("ui: hold (%s, page %s)", self.ctl.mode, self.screen.page)
            self.screen.hold(self.ctl, now)
        for topic, payload in self.screen.take_outbox():          # calibration commands from the CALIBRATE screen
            log.info("ui: calibration %s %s", topic, payload)
            self.publish(topic, payload)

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
        status = json.dumps({k: snap[k] for k in ("mode", "target", "vacuum", "cleaning", "station", "alarms")}, sort_keys=True)
        if self.mqtt_ok and status != self._last_status:
            self._last_status = status
            self.publish(T_STATUS, status, True)
            if snap["alarms"]:
                log.info("alarms: %s", "; ".join(snap["alarms"]))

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
