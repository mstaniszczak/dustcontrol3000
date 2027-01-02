# Configuration reference

There are three settings files. Only the hub's `config.yaml` describes your shop; the two firmware files hold
network details and per-device options.

| File | Where it lives | Made from |
|---|---|---|
| `hub/config.yaml` | on the Raspberry Pi | `hub/config.example.yaml` (`install.sh` copies it) |
| `firmware/gate-controller/config.py` | uploaded to the gate controller | `config.example.py` (`flash.py controller` asks and writes it) |
| `firmware/remote/config.py` | uploaded to each remote | `config.example.py` (`flash.py remote --station ...` fills it in) |

All three are in `.gitignore`: they hold passwords and stay on your machines.

## hub/config.yaml

After any change: `sudo systemctl restart dust-control`. A wrong value stops the service with a clear message
in `journalctl -u dust-control`, and `bash install.sh` checks the file too.

### mqtt

| Key | Default | |
|---|---|---|
| `host`, `port` | `127.0.0.1`, `1883` | the broker runs on the Pi itself |
| `user`, `password` | `dust`, set by `install.sh` | the same login is used by the ESP32 and the Shelly plugs |
| `client_id` | `dust-rpi` | |

### system

| Key | Default | |
|---|---|---|
| `idle_gate` | `bench1` | gate left open when nothing runs; it can't belong to a machine |
| `run_on_s` | 12 | extraction continues this long after a machine stops |
| `shelly_poll_s` | 2 | each plug is asked for its status this often |
| `stale_s` | 8 | no answer for longer = machine state unknown |
| `unknown_timeout_s` | 300 | a plug silent this long while its machine runs = the machine is treated as stopped |
| `start_mode` | `AUTO` | `AUTO` or `MANUAL` after a restart |
| `require_gate_confirm` | `true` | start the vacuum only after the gate controller confirms the gates |

### machines

One entry per machine with a Shelly Plug PM. The key is the machine's internal name.

| Key | |
|---|---|
| `label` | text on the screen and the statistics page |
| `gate` | name of its gate (from `gates`) |
| `shelly` | MQTT prefix set in that plug |
| `start_w`, `stop_w` | power thresholds in watts; `null` = not measured yet (machine ignored, alarm shown). `0 <= stop_w < start_w` |
| `start_delay_s`, `stop_delay_s` | how long the power must stay above / below the threshold (0.3 / 1.5 s) |

How to measure the thresholds: [tutorial, step 11](tutorial.md#11-power-thresholds).

### gates

The gates in screen order (up to 7 fit). Machines and benches refer to them by `name`.

| Key | |
|---|---|
| `name` | internal name; calibration is stored on the ESP32 under it, so renaming a gate needs a new calibration |
| `label` | text on the screen, up to about 12 characters |
| `pin` | ESP32 GPIO of the servo signal: 4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32 or 33 |

The hub sends this list to the gate controller, which stores it and restarts by itself, so adding a gate or
moving a servo to another pin needs no firmware change. Give `pin` for every gate or for none (then the
controller's own `GATES` list is used).

### stations

Benches without a plug, switched by a remote, the hub button or the screen.

| Key | |
|---|---|
| `label` | text on the screen |
| `gate` | its gate; one bench per gate, and not a machine's gate |

### hub_button

| Key | Default | |
|---|---|---|
| `enabled` | `false` | |
| `pin` | 26 | BCM pin, button to GND |
| `station` | `bench2` | which bench it controls |

### vacuum

| Key | Default | |
|---|---|---|
| `mode` | `manual` | `manual`: the hub only shows `VACUUM ON/OFF`. `shelly_switch`: a relay plug switches it |
| `shelly` | `shelly-vacuum` | MQTT prefix of the relay plug |
| `switch_id` | 0 | relay number in that plug |

Either way the hub publishes `ON` / `OFF` on `dust/vacuum/request`, so other automations can follow it.

### stats

| Key | Default | |
|---|---|---|
| `enabled` | `true` | |
| `db_path` | `data/stats.db` | SQLite file, relative to `config.yaml` |
| `flush_s` | 300 | how often to write to the SD card |
| `price_per_kwh`, `currency` | `null`, `""` | e.g. `0.30` and `EUR`: the cost is shown too |
| `web_port` | 8080 | old name of `web.port`, still read when there is no `web` section |

### web

The hub's web server: the page for phones, the statistics table and the ESP32 program files
([operation.md](operation.md#phone)).

| Key | Default | |
|---|---|---|
| `port` | 8080 | `http://<pi address>:<port>`; 0 = no web server. Port 80 (no number in the address) works too: the service installed by `install.sh` may open it. An install from before this was added needs it once: `sudo systemctl edit dust-control`, add `[Service]` and `AmbientCapabilities=CAP_NET_BIND_SERVICE`, save, `sudo systemctl restart dust-control` |
| `pin` | `null` | 4 to 12 digits **in quotes**, e.g. `"4711"`: the page asks for it once per phone (a cookie keeps it for a year; changing the PIN logs every phone out) and can then do everything the knob does. `null`: the page only shows the state. Five wrong PINs in a row block the login for a minute |

Plain HTTP for the local network: anyone on your Wi-Fi can see the page, and with the PIN control the gates. Never
forward the port from the internet.

### firmware

Updating the gate controller over Wi-Fi ([tutorial, section 17](tutorial.md#17-updates)).

| Key | Default | |
|---|---|---|
| `esp32_update` | `manual` | `manual`: offered on the ALARMS screen, hold the knob there to install · `auto`: installed by itself when the vacuum is off, the mode is AUTO and no machine runs (a failed attempt is retried after an hour) · `off`: never, no files served |
| `port` | `web.port` | web port for the program files when the web server is off |
| `dir` | `../firmware/gate-controller` | where the program files are taken from |

### display and encoder

BCM pin numbers of the screen and the knob (see [wiring.md](wiring.md)), plus:

| Key | Default | |
|---|---|---|
| `display.rotation` | 90 | 0 / 90 / 180 / 270 if the picture is rotated |
| `display.invert` | `false` | if the colours look like a negative |
| `display.sleep_s` | 30 | backlight off after this many idle seconds, unless the vacuum runs; 0 = never |
| `encoder.reverse` | `false` | if turning works the wrong way round |
| `encoder.hold_s` | 1.5 | hold time for AUTO ↔ MANUAL and calibration |
| `encoder.min_press_s`, `lockout_s`, `rotate_guard_s` | 0.025, 0.15, 0.15 | filters against contact bounce and noise on the button wire |

### buttons

Up / down / enter buttons, e.g. on the [hub HAT](../pcb/hub-hat)'s BUTTONS connector. They work next to the knob or
instead of it: up / down move like turning it (holding repeats), enter works like pressing it (click; hold = AUTO ↔
MANUAL, calibrate, ...). On the CALIBRATE screen, while moving the servo, up raises the pulse.

| Key | Default | |
|---|---|---|
| `enabled` | `false` | |
| `up`, `down`, `enter` | 16, 20, 21 | BCM pins (header pins 36, 38, 40); each button goes to GND |
| `repeat_s` | 0.15 | holding up / down repeats this often, after 0.5 s |

## firmware/gate-controller/config.py

| Setting | |
|---|---|
| `WIFI_SSID`, `WIFI_PASS` | your 2.4 GHz network |
| `MQTT_HOST` | the Pi's IP address (give it a fixed one in the router) |
| `MQTT_USER`, `MQTT_PASS` | the broker login from `install.sh` |
| `GATES`, `GATE_ORDER`, `DEFAULT_GATE` | fallback gate list; the hub's `gates:` list replaces it as soon as the hub connects |
| `STEP_US`, `STEP_MS` | servo speed: pulse step and time per step (12 µs every 10 ms) |
| `HOLD_MS` | the servo keeps pulling this long after arriving, then its signal is cut |
| `PULSE_MIN_US`, `PULSE_MAX_US` | hard limits for any pulse (500 / 2500 µs) |
| `BUTTON_PIN`, `BUTTON_STATION` | optional wired bench button |
| `ESPNOW`, `REMOTE_MACS`, `REMOTE_STATION_BY_MAC`, `REMOTE_DEFAULT_STATION` | remote reception; by default any remote is accepted and its packet names the bench |
| `USE_WDT` | watchdog: restart if the main loop stalls for 60 s (a version on trial after a Wi-Fi update always runs under a 120 s watchdog) |

`config.py` is uploaded only by `flash.py`; updates over Wi-Fi never touch it.

## firmware/remote/config.py

| Setting | |
|---|---|
| `STATION` | the bench this remote belongs to (a name from `stations`) |
| `HUB_MAC` | the gate controller's MAC address: it prints it at boot and publishes it on `dust/esp32/info`. With it the remote gets an acknowledgement and finds the Wi-Fi channel; without it, it broadcasts on every channel |
| `POWER_BY_BUTTON` | `True` for the battery remote where the button switches the power |
| `BUTTON_PIN`, `DEEP_SLEEP`, `AWAKE_AFTER_RESET_S` | deep-sleep variant: button pin, sleep on/off, time to stay awake after power-up for USB access |
| `LED_PIN`, `LED_ACTIVE_LOW` | optional confirmation LED |
