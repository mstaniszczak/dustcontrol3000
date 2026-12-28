#!/usr/bin/env python3
"""Update the gate controller (ESP32) over Wi-Fi with the program in this repository, and watch it happen.

    python3 tools/update_esp.py

The same as holding the knob on the hub's ALARMS screen. The running hub service does the work: it compares the
version the ESP32 reports with firmware/gate-controller, serves the files and sends the request. The ESP32
downloads them, checks the checksums, restarts and confirms; a version that does not reach the broker is replaced
by the previous one automatically. The vacuum has to be off. The very first time the ESP32 needs one USB flash
(python firmware/flash.py controller) -- older firmware cannot update itself.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mqtt import connect          # noqa: E402

HUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HUB)
from dustcontrol.firmware import Firmware   # noqa: E402

WAIT_S = 200


def main():
    wanted = Firmware().version()
    if wanted is None:
        sys.exit("firmware/gate-controller/app.py not found next to the hub folder")
    seen = {"fw": None, "vacuum": None}
    sent = [False]

    def on_message(topic, payload):
        try:
            data = json.loads(payload)
        except ValueError:
            return
        if topic == "dust/esp32/info":
            seen["fw"] = data.get("fw", "")
            if sent[0]:
                print("ESP32 reports version %s" % (seen["fw"] or "(old firmware)"))
        elif topic == "dust/esp32/ota/status" and sent[0]:
            print("ESP32: %s" % data.get("text"))
        elif topic == "dust/system/status":
            seen["vacuum"] = bool(data.get("vacuum"))

    c = connect("dust-update-esp", on_message, ["dust/esp32/info", "dust/esp32/ota/status", "dust/system/status"])
    time.sleep(1.5)                     # retained info arrives
    print("version in the repository: %s" % wanted)
    if seen["fw"] is None:
        print("the ESP32 has not reported yet (offline?) -- asking anyway")
    elif seen["fw"] == "":
        sys.exit("the ESP32 runs firmware without Wi-Fi updates: flash it by USB once (python firmware/flash.py controller)")
    elif seen["fw"] == wanted:
        print("the ESP32 already runs this version")
        return
    else:
        print("the ESP32 runs version %s" % seen["fw"])
    if seen["vacuum"] is None:
        sys.exit("no status from the hub -- is the dust-control service running?")
    if seen["vacuum"]:
        sys.exit("the vacuum is running: stop it first")
    sent[0] = True
    c.publish("dust/system/cmd", json.dumps({"esp_update": True}))
    end = time.time() + WAIT_S
    while time.time() < end:
        if seen["fw"] == wanted:
            print("done: the ESP32 runs version %s" % wanted)
            break
        time.sleep(0.5)
    else:
        print("no confirmation within %d s -- see the hub screen or: journalctl -u dust-control -n 50" % WAIT_S)
    c.loop_stop()
    c.disconnect()


if __name__ == "__main__":
    main()
