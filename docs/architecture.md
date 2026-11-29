# How it works

```mermaid
flowchart LR
    subgraph Shop
        M1[Machine] --- P1[Shelly Plug PM]
        M2[Machine] --- P2[Shelly Plug PM]
        V[Vacuum] --- PS[Shelly Plug S<br/>optional]
        R[Bench remotes<br/>ESP32-C3]
    end
    subgraph Hub["Hub — Raspberry Pi Zero"]
        B[(Mosquitto<br/>MQTT broker)]
        S[dustcontrol service]
        D[2.4&quot; screen + knob]
        W[Statistics page :8080]
    end
    C[Gate controller<br/>ESP32] -->|servo cables| G[Gates]
    P1 & P2 -- power over Wi-Fi --> B
    B <--> S
    S --> D
    S --> W
    B <--> C
    R -. ESP-NOW .-> C
    B --> PS
```

## Division of work

**Hub (Raspberry Pi, `hub/`).** Runs the MQTT broker, asks every plug for its power, decides which gates must
be open and whether the vacuum should run, draws the screen, reads the knob and keeps the statistics. The logic
(`dustcontrol/controller.py`) has no MQTT, GPIO or clock in it, so the whole system can be tested on a PC.

**Gate controller (ESP32, `firmware/gate-controller/`).** Moves the servos and reports where the gates are. It
enforces the safety rules on its own, whatever the network does:

- new gates **open first**, then the others close;
- servos move **one at a time**, slowly, and their signal is cut after each move (no buzzing, no heat);
- "everything closed" never happens: an empty target means the default gate;
- an uncalibrated gate is never moved.

It also receives the bench remotes over ESP-NOW and passes the presses to the hub.

**Plugs.** Shelly Plug PM Gen3 meters report each machine's power. A machine is running above `start_w` and
stopped below `stop_w` (hysteresis, with short delays). An optional relay plug switches the vacuum.

**Remotes (`firmware/remote/`).** One button, one ESP32-C3. A press sends a short packet with the bench name
and a random token to the gate controller, which acknowledges it; the token lets the controller drop repeats.

## Sequence when a machine starts

1. The plug reports power above `start_w` for `start_delay_s`.
2. The hub sets the target `{"open": [machine gate]}`.
3. The controller opens that gate, then closes the others, and reports `settled`.
4. Only then does the hub request the vacuum (`require_gate_confirm`).
5. The machine stops: after `stop_delay_s` + `run_on_s` the idle gate opens, the others close, the vacuum stops.

## MQTT topics

| Topic | Direction | Payload |
|---|---|---|
| `dust/gates/target` | hub → controller | `{"open": ["bandsaw"]}` (retained) |
| `dust/gates/state` | controller → hub | state of every gate, target, `settled`, uncalibrated gates, calibration (retained) |
| `dust/esp32/online` | controller → | `1` / `0` (Last Will, retained) |
| `dust/esp32/info` | controller → | `{"mac": ..., "channel": ...}` for the remotes (retained) |
| `dust/esp32/config` | hub → controller | gate names and pins from `config.yaml` (retained) |
| `dust/esp32/hb` | controller ↔ itself | heartbeat through the broker, detects dead connections |
| `dust/button/<bench>` | controller → hub | `press` (remote or wired button) |
| `dust/cal/<gate>` | → controller | pulse in µs; `/save` and `/test` with `open` / `closed` |
| `dust/vacuum/request` | hub → | `ON` / `OFF` (retained) |
| `dust/system/status` | hub → | mode, target, vacuum, active bench, alarms (retained) |
| `dust/system/cmd` | → hub | `{"mode":"MANUAL"}`, `{"toggle":"bandsaw"}`, `{"station":"bench2"}`, `{"cleaning":"toggle"}` |
| `<prefix>/rpc`, `dust/rpi/rpc` | hub ↔ plug | `Shelly.GetStatus` requests and replies |

Watch everything: `mosquitto_sub -h localhost -u dust -P '<password>' -v -t '#'`.

`dust/system/cmd` and `dust/system/status` make it easy to connect Home Assistant or Node-RED.

## Tests

```bash
cd hub && python3 -m unittest discover -s tests          # 48 tests: logic, MQTT, screen, statistics
python3 -m unittest discover -s firmware/tests           # 12 tests: controller and remote on fake MicroPython
```

The hub tests run the real gate logic from the firmware (`gates.py`) on a fake bus with fake plugs, so the whole
chain from a plug reading to a servo pulse is covered without hardware. GitHub Actions runs both on every push.
