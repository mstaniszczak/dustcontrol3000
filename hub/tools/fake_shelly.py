#!/usr/bin/env python3
"""Pretends to be a Shelly Plug PM Gen3 -- for trying the system without a machine.

    python3 tools/fake_shelly.py shelly-bandsaw 450     # "the machine draws 450 W"; Ctrl+C ends (power back to 0)
"""
import json
import sys
import time

from _mqtt import connect


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    prefix, watts = sys.argv[1], float(sys.argv[2])
    box = {"w": watts}
    client = None

    def on_message(topic, payload):
        try:
            req = json.loads(payload)
        except ValueError:
            return
        if req.get("method") == "Shelly.GetStatus":
            client.publish(req["src"] + "/rpc", json.dumps(
                {"id": req["id"], "src": prefix, "result": {"pm1:0": {"id": 0, "apower": box["w"]}}}))

    client = connect("fake-" + prefix, on_message, [prefix + "/rpc"])
    time.sleep(0.5)
    client.publish(prefix + "/online", "true", retain=True)
    client.publish(prefix + "/status/pm1:0", json.dumps({"id": 0, "apower": box["w"]}))
    print("%s: %.0f W (Ctrl+C = 0 W and quit)" % (prefix, watts))
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        box["w"] = 0.0
        client.publish(prefix + "/status/pm1:0", json.dumps({"id": 0, "apower": 0.0}))
        time.sleep(3)


if __name__ == "__main__":
    main()
