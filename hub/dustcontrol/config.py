"""Load and validate config.yaml."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import yaml


class ConfigError(Exception):
    pass


@dataclass
class Machine:
    name: str
    label: str
    gate: str
    shelly: str
    start_w: Optional[float]
    stop_w: Optional[float]
    start_delay_s: float = 0.3
    stop_delay_s: float = 1.5

    @property
    def configured(self) -> bool:
        return self.start_w is not None and self.stop_w is not None


# ESP32 pins that can drive a servo signal.  Left out: 0, 2, 5, 12, 15 (boot strapping pins),
# 1 and 3 (USB / console), 6-11 (flash memory), 34-39 (input only).
ESP_SERVO_PINS = (4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33)


@dataclass
class Gate:
    name: str
    label: str
    pin: Optional[int] = None         # ESP32 GPIO of the servo signal; None = pins stay in the controller's config.py


@dataclass
class Station:
    name: str
    label: str
    gate: str


@dataclass
class Config:
    mqtt: dict
    idle_gate: str
    run_on_s: float
    shelly_poll_s: float
    stale_s: float
    unknown_timeout_s: float
    start_mode: str
    require_gate_confirm: bool
    machines: Dict[str, Machine]
    gates: List[Gate]
    vacuum: dict
    display: dict = field(default_factory=dict)
    encoder: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)
    stations: Dict[str, Station] = field(default_factory=dict)
    hub_button: dict = field(default_factory=dict)
    buttons: dict = field(default_factory=dict)
    firmware: dict = field(default_factory=lambda: {"esp32_update": "manual"})
    web: dict = field(default_factory=lambda: {"port": 8080, "pin": None})

    @property
    def gate_names(self) -> List[str]:
        return [g.name for g in self.gates]

    @property
    def esp_layout(self) -> Optional[dict]:
        """Gate layout for the ESP32 (topic dust/esp32/config), or None when config.yaml gives no pins."""
        if not self.gates or self.gates[0].pin is None:
            return None
        return {"gates": [{"name": g.name, "pin": g.pin} for g in self.gates], "default": self.idle_gate}


def parse(raw: dict) -> Config:
    try:
        sysc = raw["system"]
        gates = [Gate(g["name"], g.get("label", g["name"].upper()), g.get("pin")) for g in raw["gates"]]
        machines = {}
        for name, m in raw["machines"].items():
            machines[name] = Machine(
                name=name, label=m.get("label", name.upper()), gate=m["gate"], shelly=m["shelly"],
                start_w=m.get("start_w"), stop_w=m.get("stop_w"),
                start_delay_s=float(m.get("start_delay_s", 0.3)), stop_delay_s=float(m.get("stop_delay_s", 1.5)))
        cfg = Config(
            mqtt=raw["mqtt"], idle_gate=sysc["idle_gate"], run_on_s=float(sysc.get("run_on_s", 12)),
            shelly_poll_s=float(sysc.get("shelly_poll_s", 2)), stale_s=float(sysc.get("stale_s", 8)),
            unknown_timeout_s=float(sysc.get("unknown_timeout_s", 300)),
            start_mode=str(sysc.get("start_mode", "AUTO")).upper(),
            require_gate_confirm=bool(sysc.get("require_gate_confirm", True)),
            machines=machines, gates=gates, vacuum=raw.get("vacuum", {"mode": "manual"}),
            display=raw.get("display", {}), encoder=raw.get("encoder", {}), stats=_stats(raw.get("stats")),
            hub_button=dict(raw.get("hub_button") or {}), firmware=_firmware(raw.get("firmware")),
            buttons=dict(raw.get("buttons") or {}))
        cfg.web = _web(raw.get("web"), cfg.stats)
        if raw.get("stations"):
            for name, s in raw["stations"].items():
                cfg.stations[name] = Station(name, s.get("label", name.upper()), s["gate"])
        else:                                   # old config: a single bench on the idle gate
            cfg.stations[cfg.idle_gate] = Station(cfg.idle_gate, "BENCH", cfg.idle_gate)
    except (KeyError, TypeError) as exc:
        raise ConfigError("missing field in config.yaml: %s" % exc)
    names = cfg.gate_names
    if len(set(names)) != len(names):
        raise ConfigError("duplicate gate name")
    pins = [g.pin for g in cfg.gates]
    if any(p is not None for p in pins):
        if any(p is None for p in pins):
            raise ConfigError("gates: give a pin for every gate or for none (missing for: %s)"
                              % ", ".join(g.name for g in cfg.gates if g.pin is None))
        for g in cfg.gates:
            if isinstance(g.pin, bool) or not isinstance(g.pin, int) or g.pin not in ESP_SERVO_PINS:
                raise ConfigError("gate %s: pin %r cannot drive a servo; allowed: %s"
                                  % (g.name, g.pin, ", ".join(str(p) for p in ESP_SERVO_PINS)))
        if len(set(pins)) != len(pins):
            dup = sorted({p for p in pins if pins.count(p) > 1})
            raise ConfigError("gates: pin %s is used by more than one gate" % ", ".join(str(p) for p in dup))
    if cfg.idle_gate not in names:
        raise ConfigError("idle_gate '%s' is not in the gates list" % cfg.idle_gate)
    if cfg.start_mode not in ("AUTO", "MANUAL"):
        raise ConfigError("start_mode must be AUTO or MANUAL")
    prefixes = set()
    for m in cfg.machines.values():
        if m.gate not in names:
            raise ConfigError("machine %s: unknown gate '%s'" % (m.name, m.gate))
        if m.gate == cfg.idle_gate:
            raise ConfigError("machine %s cannot use the idle gate" % m.name)
        if m.shelly in prefixes:
            raise ConfigError("Shelly prefix '%s' is used twice" % m.shelly)
        prefixes.add(m.shelly)
        if m.configured and not (0 <= m.stop_w < m.start_w):
            raise ConfigError("machine %s: needs 0 <= stop_w < start_w" % m.name)
    machine_gates = {m.gate for m in cfg.machines.values()}
    used = set()
    for s in cfg.stations.values():
        if s.gate not in names:
            raise ConfigError("station %s: unknown gate '%s'" % (s.name, s.gate))
        if s.gate in machine_gates or s.gate in used:
            raise ConfigError("station %s: gate '%s' is already used" % (s.name, s.gate))
        used.add(s.gate)
    hb = cfg.hub_button
    if hb.get("enabled") and hb.get("station") not in cfg.stations:
        raise ConfigError("hub_button.station '%s' is not in the stations list" % hb.get("station"))
    if cfg.buttons.get("enabled"):
        bp = [cfg.buttons.get(k) for k in ("up", "down", "enter")]
        if not all(isinstance(p, int) and not isinstance(p, bool) and 0 <= p <= 27 for p in bp) or len(set(bp)) != 3:
            raise ConfigError("buttons: up, down and enter need three different BCM pin numbers (0-27)")
    if cfg.vacuum.get("mode", "manual") not in ("manual", "shelly_switch"):
        raise ConfigError("vacuum.mode must be manual or shelly_switch")
    if cfg.firmware["esp32_update"] not in ("manual", "auto", "off"):
        raise ConfigError("firmware.esp32_update must be manual, auto or off")
    return cfg


def _web(raw, stats) -> dict:
    """The web page for phones (and the statistics page, and the ESP32 update files) on one port.
    Without a PIN the page only shows the state; with one it can also control the system."""
    w = dict(raw or {})
    port = w.get("port", stats.get("web_port", 8080))      # old configs: the statistics page's port
    try:
        w["port"] = int(port or 0)
    except (TypeError, ValueError):
        raise ConfigError("web.port must be a number (0 = no web server)")
    pin = w.get("pin")
    if pin is not None:
        pin = str(pin).strip()
        if not (pin.isdigit() and 4 <= len(pin) <= 12):
            raise ConfigError('web.pin must be 4 to 12 digits, in quotes, e.g. pin: "4711"')
    w["pin"] = pin
    return w


def _firmware(raw) -> dict:
    """Updating the gate controller over Wi-Fi.  Defaults: offered on the ALARMS screen (manual)."""
    fw = dict(raw or {})
    fw["esp32_update"] = str(fw.get("esp32_update", "manual")).lower()
    return fw


def _stats(raw) -> dict:
    """Stats settings.  The old key price_pln_kwh still works and means a price in PLN."""
    st = dict(raw or {})
    if st.get("price_per_kwh") is None and st.get("price_pln_kwh") is not None:
        st["price_per_kwh"] = st["price_pln_kwh"]
        st.setdefault("currency", "PLN")
    st.setdefault("currency", "")
    return st


def load(path: str) -> Config:
    import os
    with open(path, encoding="utf-8") as fh:
        cfg = parse(yaml.safe_load(fh))
    db = cfg.stats.get("db_path", "data/stats.db")        # a relative path starts at config.yaml's folder
    cfg.stats["db_path"] = db if os.path.isabs(db) else os.path.join(os.path.dirname(os.path.abspath(path)), db)
    return cfg
