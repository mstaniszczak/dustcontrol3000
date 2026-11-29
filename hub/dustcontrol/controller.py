"""Control logic -- no MQTT, GPIO or system clock here, so it can be tested.

Inputs: machine power from the Shelly plugs, gate state reported by the ESP32, bench buttons / remotes, panel commands.
Outputs: `target` (the set of gates that should be open), `vacuum` (should the vacuum run), `alarms`.

Rules:
  * nothing running            -> only the idle gate is open, vacuum off
  * bench button / remote      -> that bench's gate open + vacuum; a second press switches it off,
                                  a press on another bench moves the extraction there
  * a machine is running       -> its gate is open; after it stops the vacuum keeps going for run_on_s
  * two machines running       -> both gates open + an alarm; neither is closed
  * no fresh data from a plug  -> state UNKNOWN: nothing is closed on the strength of an old sample
  * the vacuum starts only after the ESP32 confirms the gates are where we want them
The "open first, then close" order is enforced by the ESP32 (firmware/gate-controller/gates.py).
"""
import logging
from typing import Dict, FrozenSet, List, Optional

from .config import Config

AUTO, MANUAL = "AUTO", "MANUAL"
RUNNING, STOPPED, UNKNOWN, UNCONFIGURED = "RUNNING", "IDLE", "UNKNOWN", "NO THRESHOLDS"

log = logging.getLogger("dust.ctl")


class MachineState:
    def __init__(self, cfg):
        self.cfg = cfg
        self.watts: Optional[float] = None
        self.last_seen: Optional[float] = None      # last power sample
        self.online: Optional[bool] = None          # from the <prefix>/online topic
        self.running = False
        self._above_since: Optional[float] = None
        self._below_since: Optional[float] = None
        self.stopped_at: Optional[float] = None     # for the run-on countdown

    def sample(self, watts: float, now: float) -> None:
        self.watts, self.last_seen = watts, now
        c = self.cfg
        if not c.configured:
            return
        if watts >= c.start_w:
            self._below_since = None
            if self._above_since is None:
                self._above_since = now
        elif watts <= c.stop_w:
            self._above_since = None
            if self._below_since is None:
                self._below_since = now
        else:                                       # inside the hysteresis band: no change of mind
            self._above_since = self._below_since = None
        self.evaluate(now)

    def evaluate(self, now: float) -> None:
        c = self.cfg
        if not self.running and self._above_since is not None and now - self._above_since >= c.start_delay_s:
            self.running, self.stopped_at = True, None
        elif self.running and self._below_since is not None and now - self._below_since >= c.stop_delay_s:
            self.running, self.stopped_at = False, now

    def fresh(self, now: float, stale_s: float) -> bool:
        return self.online is not False and self.last_seen is not None and now - self.last_seen <= stale_s

    def status(self, now: float, stale_s: float) -> str:
        if not self.cfg.configured:
            return UNCONFIGURED
        if not self.fresh(now, stale_s):
            return UNKNOWN
        return RUNNING if self.running else STOPPED


class Controller:
    def __init__(self, cfg: Config, now: float = 0.0):
        self.cfg = cfg
        self.mode = cfg.start_mode
        self.machines: Dict[str, MachineState] = {n: MachineState(m) for n, m in cfg.machines.items()}
        self.manual_open: set = set()
        self.station: Optional[str] = None          # bench whose extraction is on (AUTO)
        self.manual_vacuum = False                  # vacuum switched on by hand (MANUAL)
        self.esp_online = False
        self.gate_uncal = None
        self.gate_cal: Dict[str, list] = {}
        self.gate_state: Dict[str, str] = {}        # latest ESP32 report: name -> OPEN/CLOSED/MOVING/UNKNOWN
        self.gate_settled = False
        self.target: FrozenSet[str] = frozenset([cfg.idle_gate])
        self.vacuum = False
        self.alarms: List[str] = []
        self.notice: Optional[str] = None           # short message for the screen
        self._notice_until = 0.0
        self.tick(now)

    # ------------------------------------------------------------------ inputs
    def on_power(self, machine: str, watts: float, now: float) -> None:
        m = self.machines.get(machine)
        if m is not None:
            m.sample(watts, now)

    def on_alive(self, machine: str, now: float) -> None:
        """The plug replied without a power field: it is alive, but the sample is not refreshed."""
        m = self.machines.get(machine)
        if m is not None and m.online is None:
            m.online = True

    def on_shelly_online(self, machine: str, online: bool, now: float) -> None:
        m = self.machines.get(machine)
        if m is not None:
            m.online = online

    def on_esp_online(self, online: bool, now: float) -> None:
        self.esp_online = online
        if not online:
            self.gate_settled = False

    def on_gate_state(self, gates: Dict[str, str], settled: bool, now: float, uncal=None, cal=None) -> None:
        self.gate_state = dict(gates)
        self.gate_settled = bool(settled)
        self.gate_cal = dict(cal) if isinstance(cal, dict) else {}      # name -> [open_us, closed_us]
        # gates without calibration; None = older ESP32 firmware that does not report it
        self.gate_uncal = None if uncal is None else set(uncal)

    @property
    def cleaning(self) -> bool:
        return self.station is not None or self.manual_vacuum

    def on_button(self, station: str, now: float) -> None:
        """Button / remote of bench `station`."""
        if station not in self.cfg.stations:
            self._say("UNKNOWN BUTTON: " + str(station)[:14].upper(), now)
            return
        if self.mode == MANUAL:
            # In MANUAL the bench button still does the whole job: it opens that bench's gate, closes the others
            # (unless a machine is running -- its gate is left alone) and starts the vacuum.
            # A second press stops the vacuum; the bench gate stays open.
            st = self.cfg.stations[station]
            if self.station == station and self.manual_vacuum:
                self.station, self.manual_vacuum = None, False
                self._say(st.label + " OFF", now)
                return
            if self._auto_gates(now):
                self.manual_open.add(st.gate)
            else:
                self.manual_open = {st.gate}
            self.station, self.manual_vacuum = station, True
            self._say(st.label + " ON", now)
            log.info("manual: button %s (open now: %s)", station, ", ".join(sorted(self.manual_open)))
            return
        if self._auto_gates(now):
            self._say("MACHINE RUNNING - BUTTON IGNORED", now)
            return
        label = self.cfg.stations[station].label
        if self.station == station:
            self.station = None
            self._say(label + " OFF", now)
        else:
            self.station = station
            self._say(label + " ON", now)

    def set_mode(self, mode: str, now: float) -> None:
        if mode not in (AUTO, MANUAL) or mode == self.mode:
            return
        self.mode = mode
        if mode == MANUAL:                          # start from whatever is open now
            self.manual_open = set(self.target)
        else:
            self.manual_open = set()
        self.station, self.manual_vacuum = None, False
        self._say("MODE " + mode, now)

    def manual_toggle(self, gate: str, now: float) -> None:
        if self.mode != MANUAL or gate not in self.cfg.gate_names:
            return
        if gate in self.manual_open:
            if len(self.manual_open) == 1:
                self._say("ONE GATE MUST STAY OPEN", now)
                return
            self.manual_open.discard(gate)
            if self.station is not None and self.cfg.stations[self.station].gate == gate:
                self.station = None                 # the active bench gate was closed by hand
        else:
            self.manual_open.add(gate)
        log.info("manual: %s -> %s (open now: %s)", gate, "open" if gate in self.manual_open else "closed",
                 ", ".join(sorted(self.manual_open)))

    def toggle_cleaning(self, now: float) -> None:
        """VACUUM row on the panel / MQTT command: stop the bench extraction, or, when nothing is on,
        start it on the bench at the idle gate."""
        if self.station is not None:                # a bench is active: switch it off (AUTO and MANUAL)
            self.on_button(self.station, now)
            return
        if self.mode == MANUAL:                     # MANUAL with no active bench: vacuum only, gates untouched
            self.manual_vacuum = not self.manual_vacuum
            self._say("VACUUM " + ("ON" if self.manual_vacuum else "OFF"), now)
            return
        for s in self.cfg.stations.values():
            if s.gate == self.cfg.idle_gate:
                self.on_button(s.name, now)
                return
        if self.cfg.stations:
            self.on_button(next(iter(self.cfg.stations)), now)

    # ------------------------------------------------------------------ logic
    def _say(self, text: str, now: float, seconds: float = 4.0) -> None:
        self.notice, self._notice_until = text, now + seconds
        log.info("notice: %s", text)

    def _auto_gates(self, now: float) -> set:
        """Gates of machines that are running or in their run-on time."""
        gates = set()
        for m in self.machines.values():
            if not m.cfg.configured:
                continue
            if m.running or (m.stopped_at is not None and now - m.stopped_at < self.cfg.run_on_s):
                gates.add(m.cfg.gate)
        return gates

    def gates_confirmed(self) -> bool:
        if not (self.esp_online and self.gate_settled):
            return False
        opened = {g for g, s in self.gate_state.items() if s == "OPEN"}
        return opened == set(self.target)

    def tick(self, now: float) -> None:
        cfg = self.cfg
        for m in self.machines.values():
            m.evaluate(now)
            # the plug went silent while the machine was running: after unknown_timeout_s treat the machine
            # as stopped, so the vacuum does not run forever
            if (m.running and not m.fresh(now, cfg.stale_s) and m.last_seen is not None
                    and now - m.last_seen > cfg.unknown_timeout_s):
                m.running, m.stopped_at = False, now
                m._above_since = m._below_since = None
        running = [m for m in self.machines.values() if m.cfg.configured and m.running]
        auto_gates = self._auto_gates(now)

        if self.mode == AUTO:
            if auto_gates:
                self.station = None                 # a machine takes priority over bench extraction
            target = auto_gates or ({cfg.stations[self.station].gate} if self.station else {cfg.idle_gate})
            wanted = bool(auto_gates) or self.station is not None
        else:
            if not self.manual_open:
                self.manual_open = {cfg.idle_gate}
            target = set(self.manual_open)
            wanted = self.manual_vacuum
        self.target = frozenset(target)

        if not wanted:
            self.vacuum = False
        elif not self.vacuum:                       # start only once the gates are confirmed...
            self.vacuum = self.gates_confirmed() or not cfg.require_gate_confirm
        # ...and never stop a running vacuum just because the ESP32 went quiet

        alarms = []
        if not self.esp_online:
            alarms.append("ESP32 OFFLINE")
        elif (self.gate_uncal if self.gate_uncal is not None
              else any(s == "UNKNOWN" for s in self.gate_state.values())):
            alarms.append("GATE NOT CALIBRATED")
        for m in self.machines.values():
            st = m.status(now, cfg.stale_s)
            if st == UNKNOWN:
                alarms.append("NO DATA: " + m.cfg.label)
            elif st == UNCONFIGURED:
                alarms.append("NO THRESHOLDS: " + m.cfg.label)
        if len(running) > 1:
            alarms.append("%d MACHINES RUNNING" % len(running))
        if self.mode == MANUAL:
            for m in running:
                if m.cfg.gate not in target:
                    alarms.append("%s: GATE CLOSED" % m.cfg.label)
        if wanted and not self.vacuum:
            alarms.append("WAITING FOR GATES")
        self.alarms = alarms
        if self.notice and now >= self._notice_until:
            self.notice = None

    # ------------------------------------------------------------------ view for the screen and MQTT
    def snapshot(self, now: float) -> dict:
        by_gate = {m.cfg.gate: m for m in self.machines.values()}
        st_by_gate = {s.gate: s for s in self.cfg.stations.values()}
        rows = []
        for g in self.cfg.gates:
            m = by_gate.get(g.name)
            rows.append({
                "gate": g.name, "label": g.label,
                "want_open": g.name in self.target,
                "state": self.gate_state.get(g.name, "?") if self.esp_online else "?",
                "calibrated": None if self.gate_uncal is None else g.name not in self.gate_uncal,
                "cal": self.gate_cal.get(g.name),
                "watts": None if m is None else m.watts,
                "machine": None if m is None else m.status(now, self.cfg.stale_s),
                "station": st_by_gate[g.name].name if g.name in st_by_gate else None,
                "active": g.name in st_by_gate and st_by_gate[g.name].name == self.station,
            })
        return {"mode": self.mode, "rows": rows, "vacuum": self.vacuum, "cleaning": self.cleaning,
                "station": self.cfg.stations[self.station].label if self.station else None,
                "esp_online": self.esp_online, "alarms": list(self.alarms), "notice": self.notice,
                "target": sorted(self.target)}
