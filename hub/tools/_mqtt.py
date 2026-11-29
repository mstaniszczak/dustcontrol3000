"""Shared by the tools: connect to the broker using hub/config.yaml."""
import os
import sys

import yaml

HUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def connect(client_id, on_message=None, subs=(), config_path=None):
    import paho.mqtt.client as mqtt
    with open(config_path or os.path.join(HUB, "config.yaml"), encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)["mqtt"]
    try:
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    except AttributeError:
        c = mqtt.Client(client_id=client_id)
    if cfg.get("user"):
        c.username_pw_set(cfg["user"], cfg.get("password"))
    if on_message:
        c.on_message = lambda cl, u, m: on_message(m.topic, m.payload.decode("utf-8", "replace"))
    c.on_connect = lambda *a: [c.subscribe(s) for s in subs]
    try:
        c.connect(cfg.get("host", "127.0.0.1"), int(cfg.get("port", 1883)), keepalive=30)
    except OSError as exc:
        sys.exit("Cannot connect to the MQTT broker: %s" % exc)
    c.loop_start()
    return c
