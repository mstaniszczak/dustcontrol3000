#!/usr/bin/env python3
"""The gate controller's (ESP32) console over Wi-Fi: everything it prints, live, without a USB cable.

    python3 tools/esp_log.py              the last lines the ESP32 kept, then live (Ctrl+C to stop)
    python3 tools/esp_log.py --new        only new lines
    python3 tools/esp_log.py --restart    restart the ESP32 and watch it start

The ESP32 keeps its last 60 lines in memory and publishes every line on dust/esp32/log. A crash of its program is
saved on the board and shown after the restart as "previous run: ...". The same lines are also in the hub's log:
journalctl -u dust-control | grep esp32:
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mqtt import connect          # noqa: E402

T_LOG, T_CMD, T_ONLINE = "dust/esp32/log", "dust/esp32/cmd", "dust/esp32/online"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--new", action="store_true", help="do not ask for the kept lines")
    ap.add_argument("--restart", action="store_true", help="restart the ESP32 first")
    a = ap.parse_args()
    state = {"last": 0, "online": None}

    def on_message(topic, payload):
        if topic == T_ONLINE:
            online = payload.strip() == "1"
            if state["online"] is not None and online != state["online"]:
                print("--- ESP32 %s ---" % ("online" if online else "OFFLINE"), flush=True)
            state["online"] = online
            return
        try:
            d = json.loads(payload)
            n, up, text = int(d["n"]), int(d.get("up", 0)), str(d["text"])
        except (ValueError, KeyError, TypeError):
            return
        if d.get("dump"):
            print("  [earlier, %6.1f s after start] %s" % (up / 1000.0, text), flush=True)
            return
        if n < state["last"]:
            print("--- ESP32 restarted ---", flush=True)
        state["last"] = n
        print("%s  %s" % (time.strftime("%H:%M:%S"), text), flush=True)

    c = connect("dust-esp-log", on_message, [T_LOG, T_ONLINE])
    time.sleep(1.0)
    if state["online"] is False:
        print("the ESP32 is offline -- waiting for it (Ctrl+C to stop)")
    if a.restart:
        c.publish(T_CMD, json.dumps({"restart": True}))
        print("restart sent")
    elif not a.new:
        c.publish(T_CMD, json.dumps({"log": "dump"}))
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    c.loop_stop()
    c.disconnect()


if __name__ == "__main__":
    main()
