"""Gates: order of moves and state.  No MicroPython imports -- the same file runs in the tests on a PC.

Rules:
  * servos move one at a time (the power supply and wiring never see the sum of the currents),
  * new gates OPEN first, only then are the unneeded ones closed,
  * "everything closed" never happens: an empty target means the default gate,
  * a gate without calibration (open_us / closed_us = None) is never moved and its state is UNKNOWN,
  * after arriving the servo holds for HOLD_MS, then its signal is cut (no buzzing, no heating).

`hw` must provide: set_pulse(name, us), detach(name), sleep_ms(ms).
"""

OPEN, CLOSED, MOVING, UNKNOWN = "OPEN", "CLOSED", "MOVING", "UNKNOWN"

class GateBank:
    def __init__(self, hw, gates, order, default_gate, step_us=12, step_ms=10, hold_ms=350,
                 boot_move_ms=900, pulse_min=500, pulse_max=2500, on_change=None):
        self.hw = hw
        self.order = list(order)
        self.default = default_gate
        self.step_us, self.step_ms, self.hold_ms, self.boot_move_ms = step_us, step_ms, hold_ms, boot_move_ms
        self.pmin, self.pmax = pulse_min, pulse_max
        self.on_change = on_change
        self.cal = {}
        for name in self.order:
            g = gates[name]
            self.cal[name] = {"open": g.get("open_us"), "closed": g.get("closed_us")}
        self.state = {name: UNKNOWN for name in self.order}
        self.pulse = {name: None for name in self.order}      # last pulse sent; None = unknown
        self.target = [self.default]
        self.settled = False

    # ---------------------------------------------------------------- calibration
    def calibrated(self, name):
        c = self.cal[name]
        return c["open"] is not None and c["closed"] is not None

    def apply_cal(self, data):
        """Override the calibration with values from cal.json: {name: {"open": us, "closed": us}}."""
        for name, c in data.items():
            if name in self.cal:
                for end in ("open", "closed"):
                    if c.get(end) is not None:
                        self.cal[name][end] = self._clamp(int(c[end]))

    def jog(self, name, us):
        """Calibration: drive the servo straight to this pulse.  The gate state becomes UNKNOWN."""
        if name not in self.cal:
            return None
        us = self._clamp(int(us))
        self.hw.set_pulse(name, us)
        self.pulse[name] = us
        self.state[name] = UNKNOWN
        self.settled = False
        self._changed()
        return us

    def save_end(self, name, end):
        """Store the current pulse as the 'open' or 'closed' position.  Returns True if stored."""
        if name not in self.cal or end not in ("open", "closed") or self.pulse[name] is None:
            return False
        self.cal[name][end] = self.pulse[name]
        if self.calibrated(name):                    # the servo is at exactly this position: the state is known
            self.state[name] = OPEN if end == "open" else CLOSED
        return True

    def release(self, name):
        """Calibration: cut the servo signal (it stops pulling), keeping the last pulse."""
        if name in self.cal:
            self.hw.detach(name)

    # ---------------------------------------------------------------- movement
    def _clamp(self, us):
        return max(self.pmin, min(self.pmax, us))

    def _changed(self):
        if self.on_change:
            self.on_change()

    def _move(self, name, end):
        """Move one gate to 'open' / 'closed'.  Blocks until the move ends."""
        if not self.calibrated(name):
            self.state[name] = UNKNOWN
            return
        goal = self.cal[name][end]
        final = OPEN if end == "open" else CLOSED
        if self.state[name] == final and self.pulse[name] == goal:
            return
        self.state[name] = MOVING
        self._changed()
        cur = self.pulse[name]
        if cur is None:                              # unknown position: one jump and time to get there
            self.hw.set_pulse(name, goal)
            self.hw.sleep_ms(self.boot_move_ms)
        else:
            step = self.step_us if goal > cur else -self.step_us
            while cur != goal:
                cur += step
                if (step > 0 and cur > goal) or (step < 0 and cur < goal):
                    cur = goal
                self.hw.set_pulse(name, cur)
                self.hw.sleep_ms(self.step_ms)
        self.pulse[name] = goal
        self.hw.sleep_ms(self.hold_ms)
        self.hw.detach(name)
        self.state[name] = final
        self._changed()

    def normalize(self, names):
        """Target from the network -> list of known, calibrated gates; empty list = the default gate."""
        want = [n for n in self.order if n in names and self.calibrated(n)]
        return want or [self.default]

    def set_target(self, names):
        """Set the open gates.  Opens the missing ones first, then closes the rest."""
        want = self.normalize(names)
        self.target = want
        self.settled = False
        self._changed()
        for name in want:
            self._move(name, "open")
        if any(self.state[name] == OPEN for name in want):
            for name in self.order:
                if name not in want:
                    self._move(name, "closed")
        # else: nothing opened (no calibration) -- do not close the rest, so the airflow is never cut off
        self.settled = True
        self._changed()

    def home(self):
        """After boot: a known, safe idle state."""
        self.set_target([self.default])

    def report(self):
        return {"gates": dict(self.state), "target": list(self.target), "settled": self.settled,
                "uncal": [n for n in self.order if not self.calibrated(n)],
                "cal": {n: [self.cal[n]["open"], self.cal[n]["closed"]] for n in self.order}}
