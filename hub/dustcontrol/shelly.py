"""Shelly Gen2+/Gen3 over MQTT: reads the power from any of the three message forms.

  <prefix>/status/<component>   {"id":0,"apower":123.4,...}                 status change
  <prefix>/events/rpc           {"method":"NotifyStatus","params":{"pm1:0":{"apower":..}}}
  <src>/rpc                     {"src":"<device id>","result":{"pm1:0":{"apower":..},...}}   reply to Shelly.GetStatus
  <prefix>/online               true / false

The component name is not hard-coded (pm1:0 in the PM plug, switch:0 in a relay plug):
the first component with an "apower" field is used.
"""
import json
from typing import Optional, Tuple

REPLY_SRC = "dust/rpi"            # replies to our requests arrive on dust/rpi/rpc


def subscriptions(prefixes):
    subs = ["%s/rpc" % REPLY_SRC]
    for p in prefixes:
        subs += ["%s/status/#" % p, "%s/events/rpc" % p, "%s/online" % p]
    return subs


def poll_request(prefix: str, req_id: int) -> Tuple[str, str]:
    """Topic and payload of a full status request.  The id lets us match the reply to the plug."""
    return "%s/rpc" % prefix, json.dumps({"id": req_id, "src": REPLY_SRC, "method": "Shelly.GetStatus"})


def switch_request(prefix: str, switch_id: int, on: bool, req_id: int) -> Tuple[str, str]:
    return "%s/rpc" % prefix, json.dumps({"id": req_id, "src": REPLY_SRC, "method": "Switch.Set",
                                          "params": {"id": switch_id, "on": bool(on)}})


def _apower(obj) -> Optional[float]:
    """Power from one component or from a dict of components."""
    if not isinstance(obj, dict):
        return None
    if isinstance(obj.get("apower"), (int, float)):
        return float(obj["apower"])
    for key in sorted(obj):
        val = obj[key]
        if isinstance(val, dict) and isinstance(val.get("apower"), (int, float)):
            return float(val["apower"])
    return None


def _energy(obj) -> Optional[float]:
    """Energy counter aenergy.total (Wh) from one component or from a dict of components."""
    if not isinstance(obj, dict):
        return None
    for cand in [obj] + [obj[k] for k in sorted(obj) if isinstance(obj[k], dict)]:
        ae = cand.get("aenergy")
        if isinstance(ae, dict) and isinstance(ae.get("total"), (int, float)):
            return float(ae["total"])
    return None


def parse(topic: str, payload: bytes, prefixes, pending=None):
    """Returns (prefix, kind, value, counter_wh) or None.  The counter is None when the message has none.

    kind 'power'  -> value in watts
    kind 'online' -> True/False
    kind 'alive'  -> None (no power in the message, but the device is alive)
    `pending` is a dict {request id: prefix} for replies to Shelly.GetStatus.
    """
    try:
        text = payload.decode("utf-8") if isinstance(payload, (bytes, bytearray)) else str(payload)
    except UnicodeDecodeError:
        return None
    if topic == "%s/rpc" % REPLY_SRC:
        try:
            msg = json.loads(text)
        except ValueError:
            return None
        if not isinstance(msg, dict):
            return None
        prefix = (pending or {}).pop(msg.get("id"), None)
        if prefix is None:
            return None
        watts, energy = _apower(msg.get("result")), _energy(msg.get("result"))
        return (prefix, "power", watts, energy) if watts is not None else (prefix, "alive", None, energy)
    for prefix in prefixes:
        if not topic.startswith(prefix + "/"):
            continue
        rest = topic[len(prefix) + 1:]
        if rest == "online":
            return prefix, "online", text.strip().lower() == "true", None
        try:
            msg = json.loads(text)
        except ValueError:
            return None
        if rest.startswith("status/"):
            watts, energy = _apower(msg), _energy(msg)
        elif rest == "events/rpc" and isinstance(msg, dict):
            watts, energy = _apower(msg.get("params")), _energy(msg.get("params"))
        else:
            return None
        return (prefix, "power", watts, energy) if watts is not None else (prefix, "alive", None, energy)
    return None
