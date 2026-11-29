#!/usr/bin/env python3
"""Calibrate one gate over MQTT (the same thing the CALIBRATE screen on the hub does).

    python3 tools/calibrate.py bandsaw

The servo jumps straight to the pulse you type, so start in the middle (1500) and approach the ends in small steps.
Stored positions go to cal.json on the ESP32 and survive a restart.

After every command the tool waits for the controller's reply and tells you whether the ESP32 carried it out.
That shows whether a problem is in the network (no reply) or in the servo wiring (reply, but the servo does not move).
"""
import json
import sys
import time

from _mqtt import connect

HELP = """  number   set the pulse in us (500-2500), e.g. 1500
  + / -    10 us up / down               ++ / --   50 us
  o        store the current pulse as OPEN
  c        store the current pulse as CLOSED
  to / tc  drive to the stored open / closed position
  q        quit
  The servo holds a pulse for about 1.5 s and then lets go (so it cannot overheat against a stop).
  Storing (o / c) still works after it lets go."""

T_STATE, T_ONLINE = "dust/gates/state", "dust/esp32/online"


class Link:
    """What the ESP32 said last."""

    def __init__(self):
        self.count = 0          # number of state messages received
        self.gates = None       # latest gate states
        self.online = None      # "1" / "0" / None = nothing from the broker
        self.boots = 0          # how many times the ESP32 came back online (every boot sends "1")

    def on_message(self, topic, payload):
        if topic == T_ONLINE:
            self.online = payload.strip()
            if self.online == "1":
                self.boots += 1
        elif topic == T_STATE:
            self.count += 1
            try:
                self.gates = json.loads(payload).get("gates", {})
            except (ValueError, AttributeError):
                pass

    def wait_state(self, seen, timeout=2.0, sleep=time.sleep, clock=time.monotonic):
        """Wait for a state message newer than `seen`.  True = it arrived."""
        t0 = clock()
        while clock() - t0 < timeout:
            if self.count > seen:
                return True
            sleep(0.05)
        return self.count > seen


REBOOT = ("    THE ESP32 RESTARTED during the move.  It is almost always the power supply: a servo pushing against a stop\n"
          "    draws a lot of current and the ESP32 voltage drops.  Servos need their own 5 V supply (shared ground only),\n"
          "    and the closed position must not force the disc: store it a few steps earlier.  After a restart the\n"
          "    controller sets the gates the way the hub wants, which is why the gate may have moved straight back.")


def watch_move(link, gate, boots, timeout=8.0, sleep=time.sleep, clock=time.monotonic):
    """After a drive command: wait for the move to end and say how it ended."""
    t0 = clock()
    while clock() - t0 < timeout:
        if link.boots > boots:
            return REBOOT
        state = (link.gates or {}).get(gate)
        if state in ("OPEN", "CLOSED"):
            t1 = clock()                    # a restart right after arriving (while pushing) counts too
            while clock() - t1 < 2.0:
                if link.boots > boots:
                    return REBOOT
                sleep(0.05)
            return "    stopped: " + state
        sleep(0.05)
    return REBOOT if link.boots > boots else "    the move did not finish (the ESP32 went quiet).  Check its console: python -m mpremote connect PORT repl"


def check_start(link, gate):
    """Returns a list of warnings before calibration starts."""
    out = []
    if link.online is None and link.gates is None:
        out.append("The broker sent nothing about the ESP32.  Either the password in config.yaml is wrong or the ESP32 "
                   "never connected.  Check: systemctl is-active mosquitto  and ESP OK on the hub screen.")
    elif link.online != "1":
        out.append("The ESP32 is OFFLINE (dust/esp32/online = %r).  Check its power and Wi-Fi." % link.online)
    if link.gates is not None and gate not in link.gates:
        out.append("The ESP32 does not know gate %r.  It knows: %s.  Use a name from the gates list in config.yaml."
                   % (gate, ", ".join(sorted(link.gates)) or "(none)"))
    return out


NO_REPLY = ("    NO REPLY from the ESP32.  The command went out but the controller did not confirm it.\n"
            "    Connect the ESP32 to a computer and watch its output:  python -m mpremote connect PORT repl")
MOVED = ("    The ESP32 confirmed: a %d us signal is on the gate's pin.\n"
         "    If the servo did not move, check the wiring: signal (yellow/orange) on the right pin, red on the 5 V supply,\n"
         "    black/brown on the supply's ground AND on the ESP32's GND.")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    gate = sys.argv[1]
    link = Link()
    client = connect("dust-calibrate", link.on_message, [T_STATE, T_ONLINE])
    time.sleep(1.5)                       # retained: gate state and online arrive right after subscribing
    for line in check_start(link, gate):
        print("WARNING: " + line)
    us = 1500
    told = False
    print("Gate: %s\n%s" % (gate, HELP))
    while True:
        try:
            cmd = input("[%d us] > " % us).strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        if cmd == "q":
            break
        seen, boots = link.count, link.boots
        if cmd in ("o", "c"):
            client.publish("dust/cal/%s/save" % gate, "open" if cmd == "o" else "closed")
            if link.wait_state(seen):
                print("    stored as", "OPEN" if cmd == "o" else "CLOSED")
            else:
                print("    NOT STORED: the ESP32 did not confirm.  Set a pulse first (e.g. 1500), then store it.")
            continue
        if cmd in ("to", "tc"):
            client.publish("dust/cal/%s/test" % gate, "open" if cmd == "to" else "closed")
            if not link.wait_state(seen, 3.0):
                print(NO_REPLY)
            elif (link.gates or {}).get(gate) == "UNKNOWN":
                print("    The ESP32 did not move the gate: BOTH positions (o and c) must be stored.")
            else:
                print("    moving...")
                print(watch_move(link, gate, boots))
            continue
        step = {"+": 10, "-": -10, "++": 50, "--": -50}.get(cmd)
        if step is not None:
            us += step
        else:
            try:
                us = int(cmd)
            except ValueError:
                print(HELP)
                continue
        us = max(500, min(2500, us))
        client.publish("dust/cal/%s" % gate, str(us))
        if not link.wait_state(seen):     # the ESP32 sends the gate state after every pulse it sets
            print(NO_REPLY)
        elif not told:
            print(MOVED % us)
            told = True
    print("\nAfter calibration the hub service sets the gates itself at the next target change.")


if __name__ == "__main__":
    main()
