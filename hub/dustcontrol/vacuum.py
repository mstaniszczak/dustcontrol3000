"""Switching the vacuum.

manual        -- the service switches nothing; "the vacuum should run" is only shown on screen and sent over MQTT.
shelly_switch -- a Shelly plug with a relay (e.g. Plug S Gen3), driven with the MQTT RPC call Switch.Set.
"""
from . import shelly


class Vacuum:
    def __init__(self, cfg, publish):
        self.mode = cfg.get("mode", "manual")
        self.prefix = cfg.get("shelly", "")
        self.switch_id = int(cfg.get("switch_id", 0))
        self._publish = publish
        self._req = 900000
        self.state = None

    def set(self, on, force=False):
        if on == self.state and not force:
            return
        self.state = on
        self._publish("dust/vacuum/request", "ON" if on else "OFF", True)
        if self.mode == "shelly_switch":
            self._req += 1
            topic, payload = shelly.switch_request(self.prefix, self.switch_id, on, self._req)
            self._publish(topic, payload, False)
