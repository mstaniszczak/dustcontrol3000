"""Fake MQTT bus, fake ESP32 (the real firmware gates.py on fake hardware) and fake Shelly plugs."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "firmware", "gate-controller"))

from gates import GateBank          # noqa: E402  (firmware/gate-controller/gates.py)


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeBus:
    """In-memory broker: retained messages, a trailing '#' wildcard, immediate delivery."""

    def __init__(self):
        self.clients = []
        self.retained = {}
        self.log = []

    def client(self, on_message):
        c = _Client(self, on_message)
        self.clients.append(c)
        return c

    def route(self, topic, payload, retain, sender):
        if isinstance(payload, str):
            payload = payload.encode()
        self.log.append((topic, payload))
        if retain:
            self.retained[topic] = payload
        for c in self.clients:
            if c is not sender and c.matches(topic):
                c.on_message(topic, payload)


class _Client:
    def __init__(self, bus, on_message):
        self.bus, self.on_message, self.subs = bus, on_message, []

    def matches(self, topic):
        for s in self.subs:
            if s == topic or (s.endswith("/#") and topic.startswith(s[:-1])):
                return True
        return False

    def subscribe(self, topic):
        self.subs.append(topic)
        for t, p in list(self.bus.retained.items()):
            if t == topic or (topic.endswith("/#") and t.startswith(topic[:-1])):
                self.on_message(t, p)

    def publish(self, topic, payload, retain=False):
        self.bus.route(topic, payload, retain, self)


class FakeHw:
    """ESP32 hardware: records pulses and advances the shared clock."""

    def __init__(self, clock):
        self.clock = clock
        self.pulses = {}
        self.attached = set()
        self.max_attached = 0
        self.history = []

    def set_pulse(self, name, us):
        self.pulses[name] = us
        self.attached.add(name)
        self.max_attached = max(self.max_attached, len(self.attached))
        self.history.append((name, us))

    def detach(self, name):
        self.attached.discard(name)

    def sleep_ms(self, ms):
        self.clock.t += ms / 1000.0


class FakeEsp:
    """Behaves like the gate controller main.py: listens for the target, reports state."""

    def __init__(self, bus, clock, gates_cfg, order, default="bench1"):
        self.hw = FakeHw(clock)
        self.snapshots = []
        self.client = bus.client(self._on_message)
        self.bank = GateBank(self.hw, gates_cfg, order, default, on_change=self._publish)
        self.client.publish("dust/esp32/online", "1", True)
        self.bank.home()
        self.client.subscribe("dust/gates/target")
        self.client.subscribe("dust/cal/#")

    def _publish(self):
        rep = self.bank.report()
        self.snapshots.append(json.loads(json.dumps(rep)))
        self.client.publish("dust/gates/state", json.dumps(rep), True)

    def _on_message(self, topic, payload):
        if topic == "dust/gates/target":
            names = json.loads(payload).get("open", [])
            if self.bank.normalize(names) != self.bank.target or not self.bank.settled:
                self.bank.set_target(names)
        elif topic.startswith("dust/cal/"):
            parts = topic[len("dust/cal/"):].split("/")
            payload = payload.decode() if isinstance(payload, bytes) else payload
            if len(parts) == 1:
                self.bank.jog(parts[0], int(payload))
            elif parts[1] == "save" and self.bank.save_end(parts[0], payload):
                self._publish()
            elif parts[1] == "test":
                self.bank._move(parts[0], payload)
                self._publish()

    def die(self):
        self.client.publish("dust/esp32/online", "0", True)
        self.client.subs = []


class FakeShelly:
    """Plug PM Gen3: answers Shelly.GetStatus and reports power changes."""

    def __init__(self, bus, prefix, component="pm1:0", clock=None, counter=True):
        self.prefix, self.component, self.watts, self.alive = prefix, component, 0.0, True
        self.clock, self.counter, self.total_wh, self._t = clock, counter, 1234.5, (clock.t if clock else 0.0)
        self.client = bus.client(self._on_message)
        self.client.subscribe(prefix + "/rpc")
        self.client.publish(prefix + "/online", "true", True)

    def _status(self):
        if self.clock is not None:                      # the energy counter counts like in a real plug
            self.total_wh += self.watts * (self.clock.t - self._t) / 3600.0
            self._t = self.clock.t
        st = {"id": 0, "apower": self.watts, "voltage": 231.0}
        if self.counter:
            st["aenergy"] = {"total": round(self.total_wh, 4)}
        return st

    def _on_message(self, topic, payload):
        if not self.alive:
            return
        req = json.loads(payload)
        if req.get("method") == "Shelly.GetStatus":
            self.client.publish(req["src"] + "/rpc", json.dumps(
                {"id": req["id"], "src": self.prefix, "dst": req["src"],
                 "result": {"sys": {"uptime": 5}, self.component: self._status()}}))

    def set(self, watts):
        st = self._status()                             # close the energy at the old power
        self.watts = float(watts)
        st["apower"] = self.watts
        if self.alive:
            self.client.publish("%s/status/%s" % (self.prefix, self.component), json.dumps(st))


class BusAdapter:
    """What App expects: publish / subscribe."""

    def __init__(self, bus, app_ref):
        self.client = bus.client(lambda t, p: app_ref[0].on_message(t, p))

    def publish(self, topic, payload, retain=False):
        self.client.publish(topic, payload, retain)

    def subscribe(self, topic):
        self.client.subscribe(topic)


class FrameSink:
    """Fake screen: remembers the last frame."""
    last = None
    lit = True

    def set_backlight(self, on):
        self.lit = bool(on)

    def show(self, image):
        self.last = image
