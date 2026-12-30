# Using the hub

Everything is done with one knob: **turn** to select a row, **click** to act, **hold** (1.5 s) to switch mode.

## AUTO mode

The normal mode. The Shelly plugs tell the hub which machine is running; the hub opens its gate, closes the
others and starts the vacuum.

| Machine running | Nothing running |
|---|---|
| ![a machine running](img/screen_auto_machine.png) | ![idle](img/screen_auto_idle.png) |

- **Nothing running:** only the idle gate (`idle_gate`, usually a bench) is open, the vacuum is off.
- **A machine starts:** its gate opens first, then the others close, and only when the gate controller confirms
  the gates does the vacuum start. After the machine stops, extraction continues for `run_on_s` seconds.
- **Two machines at once:** both gates stay open and an alarm is shown.
- **No data from a plug:** the machine state is unknown, shown as `?`; nothing is closed because of an old reading.
- The column on the right is the live power of each machine. Before you set its thresholds it is shown in amber.

### Benches

Benches have no plug: a **remote**, the **hub button** or a **click on the bench row** starts extraction there.
A second press stops it, a press on another bench moves it. A machine that starts takes over from the bench.

![bench active](img/screen_auto_bench.png)

## MANUAL mode

Hold the knob to switch between AUTO and MANUAL (the header turns amber). Now a click on a gate row opens or
closes that gate, and a click on `VACUUM` switches the vacuum. The last open gate cannot be closed, so the
vacuum never pulls against closed gates. The plugs do not move gates in MANUAL, but a machine running behind a
closed gate raises an alarm. Bench buttons and remotes still work.

![manual mode](img/screen_manual.png)

To go back to AUTO, hold on the header, on the `VACUUM` row or on the footer.

## Calibrating a gate

Each servo needs two positions: open and closed. In MANUAL, select the gate and **hold**: the `CALIBRATE` screen
opens.

![calibration](img/screen_calibrate.png)

1. `MOVE` + click: now turning moves the servo by `STEP` (click `STEP` to cycle 10 → 2 → 50 µs). Click to stop.
2. Drive to fully open and choose `SAVE AS OPEN`.
3. Drive to closed — the disc or blade just touching the gasket, without forcing it — and choose `SAVE AS CLOSED`.
4. `TEST OPEN` / `TEST CLOSED` drive to the stored positions. Hold to leave.

Nothing moves until you use `MOVE`. The servo holds a pulse for 1.5 s and then lets go, so it cannot burn out
against an end stop. Positions are stored on the ESP32 (`cal.json`) under the gate's name and survive restarts.
Approach the ends of a strong DS3218 in small steps.

Until a gate is calibrated it never moves and shows `NO CAL.`; `READY` means calibrated but not moved since boot.

The same can be done from a terminal on the Pi: `python3 tools/calibrate.py <gate name>`.

## Alarms

The footer shows one alarm, with `+N more` when there are others. Turn past the `VACUUM` row until the footer is
selected and click: the `ALARMS` screen lists them all.

| Footer | Full list |
|---|---|
| ![alarm in the footer](img/screen_alarm_footer.png) | ![alarm list](img/screen_alarms.png) |

| Alarm | Meaning |
|---|---|
| `ESP32 OFFLINE` | the gate controller is not connected to the broker |
| `GATE NOT CALIBRATED` | at least one gate has no stored positions |
| `NO DATA: <machine>` | no answer from that machine's plug for `stale_s` seconds |
| `NO THRESHOLDS: <machine>` | `start_w` / `stop_w` not set yet; the machine is ignored |
| `2 MACHINES RUNNING` | both gates are open, suction is split |
| `<machine>: GATE CLOSED` | MANUAL mode, a machine runs behind a closed gate |

### Updating the gate controller

When the hub has a newer controller program than the ESP32 runs (after `install.sh --update`), the footer says
`ESP32 UPDATE: SEE ALARMS` in blue and the ALARMS screen starts with two blue lines. Stop the vacuum, open ALARMS and
**hold** the knob: `ESP32 UPDATE STARTED`, `ESP32 RESTARTING WITH NEW VERSION`, then `ESP32 UPDATED` (about half a
minute; the gates stay where they are and do not move meanwhile). If something fails the old program keeps
running and the footer tells why. `ESP32: USB FLASH ONCE FOR UPDATES` means the controller's firmware is older than
this feature: flash it by USB once. With `esp32_update: auto` this all happens by itself when the shop is idle.
| `WAITING FOR GATES` | the vacuum is wanted, but the controller has not confirmed the gates yet |

The bottom line also shows `ESP OK` / `MQTT OK`, the links to the gate controller and the broker.

## Statistics

Turn up to the header (it reads `> STATISTICS`) and click. Energy and run time per machine; turning changes the
range (today, 7 days, 30 days, 6 months, year, all time). With `price_per_kwh` set, the cost is shown too.

![statistics](img/screen_statistics.png)

The same data, with any two dates and a chart per day, is at `http://<pi address>:8080/stats`:

![statistics page](img/web_statistics.png)

Energy comes from the meter inside each Shelly plug, so it includes standby power and time when the hub was off.
Run time and the number of starts come from the hub's thresholds. From a terminal:
`python3 tools/stats_report.py --days 30`.

## Phone

Everything the screen and the knob do also works from a phone (or any browser) on the same network:
`http://<pi address>:8080`. On the phone, "Add to Home screen" makes it look like an app.

![the page for phones](img/web_phone.png)

- **Gates**: AUTO / MANUAL, the vacuum with a Clean / Stop button, every gate with its state and the machine's power.
  In AUTO, tap a bench to start or stop its extraction (machine gates follow their machines); in MANUAL, tap any
  gate to open or close it, or the slider icon next to it to calibrate.
- **Calibrate**: − / + by 10, 2 or 50 µs, Save as OPEN / CLOSED (only after a move, as on the screen), Test open /
  closed. MANUAL mode only.
- **Alarms**: the full list, and the ESP32 update with an Install over Wi-Fi button.
- **Statistics**: the same ranges as on the screen, with a chart per day.

The page updates by itself. Set `web.pin` in `config.yaml` to control from it; without a PIN it only shows the
state ([configuration](configuration.md#web)). Screen and phone always show the same thing: a tap on the phone
goes through the same code as the knob.

## Screen sleep

After `display.sleep_s` seconds (30 by default) without touching the knob the backlight goes off, unless the vacuum
is running. The first turn or click only wakes it up. Remotes and the hub button always work.
