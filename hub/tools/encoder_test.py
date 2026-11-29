#!/usr/bin/env python3
"""Test the encoder and the hub button without the service: prints every change on their pins.

Stop the service first (`sudo systemctl stop dust-control`), then, from the hub folder:
    python3 tools/encoder_test.py
For 30 s turn the knob one detent at a time and press it.  1 = contact closed to GND.

Reading the result:
  * S1 and S2 change in turn while turning   -> encoder and wires are fine
  * only one of them changes                 -> the other wire is on the wrong pin or not connected
  * nothing changes                          -> both signal wires or the encoder's GND
At the end the script counts the changes, so you can work out how many there are per detent.
"""
import sys
import time
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUB))
from dustcontrol.config import load          # noqa: E402
from gpiozero import DigitalInputDevice      # noqa: E402

cfg = load(HUB / "config.yaml")
pins = {"S1": int(cfg.encoder["a"]), "S2": int(cfg.encoder["b"]), "KEY": int(cfg.encoder["key"])}
if cfg.hub_button.get("enabled"):
    pins["HUB"] = int(cfg.hub_button["pin"])
dev = {n: DigitalInputDevice(p, pull_up=True) for n, p in pins.items()}
print("BCM pins:", ", ".join("%s=GPIO%d" % kv for kv in pins.items()))
print("Turn one detent at a time and press, 30 s...")
last, changes, t0 = None, {n: 0 for n in pins}, time.time()
while time.time() - t0 < 30:
    s = tuple(int(dev[n].value) for n in pins)
    if s != last:
        if last is not None:
            for n, a, b in zip(pins, last, s):
                changes[n] += a != b
        print("%6.2f s  " % (time.time() - t0) + "  ".join("%s=%d" % (n, v) for n, v in zip(pins, s)))
        last = s
    time.sleep(0.0005)
print("Changes: " + ", ".join("%s %d" % kv for kv in changes.items()))
if changes["S1"] and changes["S2"]:
    print("Both encoder channels work.  Divide the S1+S2 changes by the number of detents you turned.")
elif changes["S1"] or changes["S2"]:
    print("Only one channel works: check the %s wire." % ("S2" if changes["S1"] else "S1"))
else:
    print("Neither channel changed: check the S1, S2 and GND wires of the encoder.")
