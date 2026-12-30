# Build tutorial

From an empty bench to gates that open by themselves. Plan on a weekend for printing and soldering and an evening
for the software. You need a 3D printer, a soldering iron, a computer with Python 3, and a 2.4 GHz Wi-Fi network
in the shop.

**Contents:** [1. Plan](#1-plan-your-system) · [2. Files](#2-get-the-files) · [3. Test prints](#3-test-prints) ·
[4. Gates](#4-print-and-assemble-the-gates) · [5. Gate controller](#5-build-the-gate-controller) ·
[6. Hub](#6-build-the-hub) · [7. Hub software](#7-install-the-hub-software) · [8. config.yaml](#8-describe-your-shop) ·
[9. Flash the controller](#9-flash-the-gate-controller) · [10. Shelly plugs](#10-shelly-plugs) ·
[11. Power thresholds](#11-power-thresholds) · [12. Calibration](#12-calibrate-the-gates) ·
[13. Remotes](#13-bench-remotes) · [14. Vacuum](#14-vacuum) · [15. Test run](#15-test-run) ·
[16. Troubleshooting](#16-troubleshooting) · [17. Updates](#17-updates)

## 1. Plan your system

Draw your shop and answer three questions:

1. **Which machines get a gate and a plug?** Every machine that should start the extraction by itself needs a
   Shelly Plug PM and its own gate.
2. **Which benches get a gate?** Hand-work spots (sanding, planing, carving) are switched with a remote, the hub
   button or the knob. One of them becomes the **idle gate**, open whenever nothing runs, so the vacuum never
   pulls against closed gates.
3. **Which gate type for each branch?** Butterfly (MG90S, compact, fine dust, not completely tight), slide
   (DS3218, open bore, chips and shavings), open slide (DS3218, small housing, the blade comes out of it) or pivot
   (DS3218, flat housing). See the table in [bom.md](bom.md#gates-one-row-per-gate).

Up to 7 gates fit on the screen; the ESP32 has 15 usable servo pins. Keep the pipe runs short and use as few
sharp bends as possible: a shop vacuum loses suction quickly in long, narrow pipes.

Then collect the parts from the [bill of materials](bom.md).

## 2. Get the files

```bash
git clone https://github.com/mstaniszczak/dustcontrol3000.git
cd dustcontrol3000
```

(or *Code → Download ZIP* on GitHub). The ready STL files are in `stl/`, the generators in `cad/`.

## 3. Test prints

Print the small test pieces first; [printing.md](printing.md#print-these-first) explains them.

1. **Pipe fit rings** (`stl/pipe_fit_test/pipe_fit_set_all.stl`): push each ring onto the bare end of your pipe.
   The right one goes on by hand with light, even friction and does not fall off when you shake the pipe. If it is
   not ring 0.3, set `SOCKET_DIAMETER_CLEARANCE` in `cad/gates.py`, `cad/open_slide_gate.py` and `cad/pivot_gate.py`.
2. **Gasket groove coupon** (`stl/test_coupons/gasket_groove_test.stl`): press 1.75 mm TPU filament into each
   groove; use the narrowest one where it stays in.
3. **Insert holes** (`stl/test_coupons/insert_fit_test.stl`): melt an M3 heat-set insert into each hole; take the
   one that goes in with light pressure and does not turn when a screw is tightened. If it is not 4.4 mm (3
   notches), set `M3_INSERT_PILOT_D` in every script in `cad/` (they all have the same setting).
4. **Servo dimensions:** compare your servos with the `SERVO_*` (MG90S) and `DS_*` (DS3218) values in the
   scripts. The horn height (`SERVO_HORN_FACE_FROM_EAR`) varies most between makers.

If anything changed, regenerate: create the Python environment once (`cad\setup_venv.bat` on Windows,
`bash cad/setup_venv.sh` on Linux / macOS), then run `cad/build_all.py` with `.venv`'s Python.

## 4. Print and assemble the gates

Print one complete set per gate ([printing.md](printing.md#gates)). Melt the M3 heat-set inserts in with a
soldering iron at about 220 °C (PLA) or 250 °C (PETG), straight and flush.

**Gasket cord.** Cut 1.75 mm TPU filament to length and press it into the grooves with a blunt tool; it should
stay there without glue. Butt the ends together without overlapping.

### Butterfly gate

1. Press the cords into the grooves of the right half and of both seat inserts.
2. Glue the seat inserts into the pipe sockets. **The two inserts are different:** the left one (shorter sleeve)
   goes into the left socket, against the flat side of the disc; the right one (longer sleeve) goes into the right
   socket, on the side with the shaft hump. Two identical inserts and the disc cannot close.
3. Hub: either the horn from the servo kit screwed to `butterfly_horn_hub`, or `butterfly_spline_hub` pressed
   straight onto the servo shaft (its teeth cut their own grooves).
4. Put the hub on the rotor's square tenon, lay rotor and servo into the left half, close with the right half,
   6 × M3×14.
5. The rotor must turn freely by hand before the servo is connected. If it is tight, ease the shaft with a file
   or sandpaper; printed shafts lying flat come out slightly oval.

### Slide gate

1. Cords into the base and the roof grooves.
2. Stack base → frame → blade with its rack and the pinion → roof, 8 × M3×16.
3. On the bench: servo through the cap window, 4 ear screws, horn screwed to `slide_horn_hub`, hub onto the servo,
   centre screw through the hub.
4. Drop the cap with the servo onto the pinion tenon, 3 × M3×8.
5. Mount the gate with the clean-out cap facing **down**; open it only with the vacuum off.

### Open slide gate

1. Cord rings into the grooves around the bore in the base and the roof (a drop of CA glue at the joint).
2. Stack base (grooved face up) → the two frame rails → blade with its rack (the small tab on its plain edge faces up and goes into
   the pocket in the upper half of the straight rail; the lower half of the rail guides the blade edge along its whole
   length: it stops the blade at both ends, so it cannot slide out) and the pinion → roof,
   6 × M3×16. The screw through the straight rail right behind the tab is the closed-side end stop.
3. Screw the round horn from the servo kit onto the end of the pinion shaft that sticks out of the roof (2–4 small
   self-tapping screws; no centre screw). On the bench: servo through the cap window, 4 ear screws.
   (With `DRIVE = 'SPLINE'` there is no horn: the pinion goes straight onto the servo shaft.)
4. Move the servo to the middle of its range (connect it and jog it from the calibration screen) and slide the
   blade half open. Lower the cap with the servo straight down so the servo spline goes into the horn (spline
   version: press it down so the spline cuts into the socket), and pull it home with 4 × M3×8. The servo lies under the housing, pointing away from the blade exit.
5. Wiring: screw the junction box (`wago_box`) to the wall next to the gate, or stick the tape version on with
   double-sided foam tape (clean, dry wall). Cut the plug off the servo cable and
   lay it into the notch at the lid end of the box; the cable from the controller goes into the notch at the other
   end. Put a zip tie round each cable through the tunnel under the little bridge behind its notch, join the wires
   with the three WAGO 221-2411 (signal, +5 V, GND) and slide the lid in from the servo end until its hook snaps
   behind the end wall; it also closes both notches. To open, lift the tab at the end of the lid and slide it out.
6. Leave free space on both blade sides of the gate: open, the blade sticks out a bit more than one pipe diameter on
   the exit side (58 mm at 50 mm pipe, 82 mm at 75, 112 mm at 110); closed, the window end sticks out on the other side
   (66 / 90 / 120 mm). Both ends always stay outside the housing: closed, the exit end still shows 5 mm; open, the
   window end still shows 13 mm. That is on purpose: the pinion pushes on one edge and tilts the blade slightly, and
   an end that went inside the housing could catch the slot edge on the way back out (`BLADE_TAIL_OUT`,
   `BLADE_TIP_EXTRA`). At 110 mm the blade is 254 mm long: it needs a 256 mm bed. Keep fingers away from the blade while the system is powered.
7. Changing the blade without opening the housing: take the cap with the servo off (4 × M3×8; the pinion then turns
   freely), take out the end-stop screw behind the tab and slide the blade out through the tip end (the window end).
   New blade in the same way, end-stop screw back, then the servo as in step 4 and calibrate again.

### Pivot gate

1. Screw the round horn to the flat side of `pivot_plate` (two kit screws).
2. Cord rings into the base and the cover; spacer on the base; plate in (boss into its seat); check it swings.
3. Cover on, 12 × M3×16; do not overtighten, the plate must still swing.
4. Push the servo in, spline into the horn, 4 ear screws. Clean-out lids: 4 × 2 × M3×8.

Leave a loop of cable at every gate so it can be taken out for cleaning.

## 5. Build the gate controller

Solder the perfboard as in [wiring.md](wiring.md#gate-controller-esp32): ESP32 in female headers, one 3-pin
header per servo with a 330 Ω resistor in the signal, the 5 V terminal with the 1N5819 diode and the capacitors.
Check with a multimeter that +5 V and GND are not shorted.

Put the board in the printed box (`stl/controller_enclosure/`), mount the box near the gates, lead the cables
through the slots with a cable tie behind each slot as strain relief, close the lid.

Before connecting servos: power on, check 5.0–5.2 V on the servo rail and about 4.7 V on the ESP32's VIN.

## 6. Build the hub

1. Solder the screen and the encoder to the tips of the Pi's header pins as in
   [wiring.md](wiring.md#hub-raspberry-pi--screen--encoder), heat-shrink on every joint.
2. Test everything on the bench (step 7) **before** closing the box.
3. Inserts into the shell; encoder through its hole (washer and nut from the front, then the knob); screen glass
   to the front, held by the clamp; Pi on the back plate, component side towards the screen, ports down.
4. Back plate into the shell, 4 × M3×8. Two wall screws 70 mm apart, about 6 mm proud: hang the box on the
   keyholes and slide it down.

## 7. Install the hub software

1. With **Raspberry Pi Imager** write **Raspberry Pi OS Lite (32-bit)** to the microSD card. In the Imager
   settings set a host name (e.g. `dustcontrol`), your user and password, the shop Wi-Fi, and enable SSH.
2. Boot the Pi (the first start takes a few minutes) and log in: `ssh <user>@dustcontrol.local`.
3. Run the installer:

   ```bash
   curl -sSL https://raw.githubusercontent.com/mstaniszczak/dustcontrol3000/main/hub/install.sh | bash
   ```

   It clones the repository to `~/dustcontrol3000`, installs the packages, enables SPI, sets up the Mosquitto
   broker (it asks you to choose a broker password), creates `hub/config.yaml`, checks it and starts the
   `dust-control` service. It prints the Pi's IP address at the end — note it.
4. In your router, give the Pi a **fixed IP address** (DHCP reservation). The ESP32 and the plugs connect to it
   by address.

The screen now shows the main page with `ESP32 OFFLINE` and `NO THRESHOLDS` alarms — that is expected. If the
picture is rotated or inverted, or the knob turns the wrong way, see `display.rotation`, `display.invert`,
`encoder.reverse` in [configuration.md](configuration.md#display-and-encoder).

The installer can be run again at any time; `bash ~/dustcontrol3000/hub/install.sh --update` updates to the
latest version.

## 8. Describe your shop

Edit `~/dustcontrol3000/hub/config.yaml` on the Pi (`nano` is fine):

- `gates:` one line per gate in screen order: an internal `name`, the `label` shown on screen and the ESP32 `pin`
  its servo is wired to;
- `machines:` one block per machine: its `gate`, the MQTT prefix of its plug (`shelly`), thresholds `null` for now;
- `stations:` the benches and their gates;
- `system.idle_gate`: the bench gate that stays open when nothing runs.

Then `sudo systemctl restart dust-control`. The full list of settings is in [configuration.md](configuration.md).
To see how your labels fit on the screen without a Pi: `python3 hub/tools/render_screens.py --config hub/config.yaml`.

## 9. Flash the gate controller

On your computer, with the ESP32 on USB:

1. Install Python 3. On Windows, if no COM port appears, install the USB driver for your board (CP210x or CH340).
2. Download MicroPython for **ESP32_GENERIC** from <https://micropython.org/download/ESP32_GENERIC/> (the `.bin`).
3. Run:

   ```bash
   python firmware/flash.py controller --firmware ESP32_GENERIC-xxxx.bin
   ```

   The first time it asks for your Wi-Fi name and password, the Pi's IP address and the broker password, and saves
   them in `firmware/gate-controller/config.py`. It then erases the board, writes MicroPython, uploads the program
   and installs the MQTT library. This is the only time the controller needs USB: later versions go to it over
   Wi-Fi from the hub ([17. Updates](#17-updates)), so it can live in its box with the gates wired up.

After a few seconds the hub shows `ESP OK` at the bottom. The hub has sent its gate list; the controller stores it
and restarts once by itself. Until the gates are calibrated nothing moves.

Watch what the controller prints: `python -m mpremote connect <port> repl` (exit with Ctrl+]). Note the MAC
address it prints at boot, you need it for the remotes. Later the same output is available over Wi-Fi, on the Pi:
`python3 tools/esp_log.py`.

## 10. Shelly plugs

Set up each plug in the Shelly app or its web page, on the same Wi-Fi, then **Settings → MQTT**:

| Field | Value |
|---|---|
| Enable | on |
| Server | `<pi address>:1883` |
| User / Password | `dust` / the broker password |
| MQTT prefix | the `shelly` value of that machine in `config.yaml`, e.g. `shelly-bandsaw` |
| RPC over MQTT | on (the hub asks every plug for its status) |
| RPC status notifications / generic status updates | on |

The plug restarts. Within a few seconds the hub shows its live power next to the machine (in amber while the
thresholds are not set). If you see `NO DATA: <machine>`, the prefix or the password does not match.

## 11. Power thresholds

For every machine, with its plug connected:

1. Machine off (plugged in): note the power on the hub screen — e.g. 1 W.
2. Machine running without load: note the power — e.g. 180 W.
3. Set `stop_w` a little above the first value and `start_w` about halfway between the two:

   ```yaml
   start_w: 90
   stop_w: 10
   ```

4. `sudo systemctl restart dust-control`. The amber number turns grey, and green with `RUNNING` when the machine
   starts.

Machines with an electronic speed control or a light may draw a few watts at rest; keep `stop_w` above that.

## 12. Calibrate the gates

On the hub: hold the knob (MANUAL), select a gate, hold again: the `CALIBRATE` screen. Drive the servo to fully
open, `SAVE AS OPEN`, to just closed (touching the gasket, not forcing it), `SAVE AS CLOSED`, and check with
`TEST OPEN` / `TEST CLOSED`. Step by step, with pictures: [operation.md](operation.md#calibrating-a-gate).

Start every servo from the middle and approach the ends in small steps: a DS3218 is strong enough to break a
printed part. Open slide gate with the two-colour blade: save each end where its white mark shows in full right at
the housing edge; later, a mark that does not show at an end means the gate did not get there. When all gates are calibrated, hold on the header to return to AUTO: the `GATE NOT CALIBRATED`
alarm disappears and the idle gate opens.

## 13. Bench remotes

Print `stl/remote_enclosure/`, wire the board, the microswitch and the battery holder ([wiring.md](wiring.md#bench-remote)).
Flash MicroPython for **ESP32_GENERIC_C3** and the program, one remote per bench:

```bash
python firmware/flash.py remote --firmware ESP32_GENERIC_C3-xxxx.bin --station bench2 --hub-mac 34:85:18:aa:bb:cc
```

`--hub-mac` is the controller's MAC address from step 9 (also on MQTT topic `dust/esp32/info`). With it the remote
gets an acknowledgement and finds the Wi-Fi channel by itself. For the battery remote whose button switches the
power, set `POWER_BY_BUTTON = True` in `firmware/remote/config.example.py` first.

A press now opens that bench's gate and starts the vacuum; a second press stops it.

## 14. Vacuum

- **Manual** (`vacuum.mode: manual`, the default): switch the vacuum yourself when the screen shows `VACUUM ON`.
- **Automatic** (`vacuum.mode: shelly_switch`): plug the vacuum into a Shelly Plug S (relay), set its MQTT the same
  way as the others, put its prefix in `vacuum.shelly`. The vacuum must start as soon as it gets power: leave its
  own switch on and turn off its built-in power-tool auto-start, if it has one.

The vacuum only starts after the controller confirms the gates, and keeps running `run_on_s` seconds after a
machine stops.

## 15. Test run

Without touching a machine, pretend one is running (on the Pi, from `~/dustcontrol3000/hub`):

```bash
python3 tools/fake_shelly.py shelly-bandsaw 450
```

The hub shows `BANDSAW … 450 W`, its gate opens, the idle gate closes, `VACUUM` turns `ON`. Ctrl+C drops the
power to 0; after the run-on time everything returns to idle.

Then switch on a real machine. Live log: `journalctl -u dust-control -f`.

## 16. Troubleshooting

| Symptom | Likely cause |
|---|---|
| No COM port for the ESP32 (Windows) | USB driver missing (CP210x or CH340), or a charge-only USB cable |
| `could not enter raw repl` while flashing | the running program did not stop in time: run `flash.py` again; on a remote press RESET first |
| Screen white | DC / RST swapped, or CS not on CE0 |
| Screen dark | BL not on GPIO18, or no 3.3 V |
| Picture rotated / negative | `display.rotation` / `display.invert` |
| Knob turns the wrong way | `encoder.reverse: true` |
| Service does not start, white screen | an error in `config.yaml` (e.g. `stop_w` not lower than `start_w`): see `journalctl -u dust-control -n 20`; `bash install.sh` also checks the file |
| `ESP32 OFFLINE` | wrong Wi-Fi or broker password in the controller's `config.py`, a 5 GHz-only network, or a changed Pi address |
| `NO DATA: <machine>` | plug MQTT prefix or password wrong, or RPC over MQTT off |
| The ESP32 restarts when a servo moves | power: servos on their own 5 V supply with a common ground, thick enough wires, the capacitor; do not let the closed position force the gate |
| A servo jitters at rest | noise on a long signal cable: 330 Ω series resistor, cable away from 230 V; the firmware holds the line low between moves |
| Butterfly will not close | the two seat inserts swapped or both the same; cord standing too proud |
| Butterfly rotor too stiff for the MG90S | ease the shaft (or raise `ROTOR_SHAFT_UNDERSIZE` and reprint the rotor) |
| Remote: 3 quick blinks | no acknowledgement: wrong `--hub-mac`, controller off, or out of range |
| Two machines on, suction weak | expected: both gates stay open; the alarm reminds you |
| `ESP32: USB FLASH ONCE FOR UPDATES` | the controller runs firmware from before Wi-Fi updates: `python firmware/flash.py controller` once |
| `ESP32 UPDATE FAILED: …` | the text says why (checksum, no space, network); the old program keeps running. Try again from ALARMS |
| ESP32 went back to the previous version after an update | the new one crashed or did not reach the broker three starts in a row: see `tools/esp_log.py` and the hub log |
| Anything odd on the gate controller | its console over Wi-Fi: `python3 tools/esp_log.py` (last 60 lines, then live; a crash shows as `previous run: …`); `--restart` restarts it |

Still stuck? Watch the MQTT traffic: `mosquitto_sub -h localhost -u dust -P '<password>' -v -t '#'`, and open an
issue with the log.

## 17. Updates

**Hub:** `bash ~/dustcontrol3000/hub/install.sh --update` pulls the latest version from GitHub, keeps your
`config.yaml` and the statistics, and restarts the service.

**Gate controller, over Wi-Fi:** the update brings the hub's copy of `firmware/gate-controller` with it. When the
version the ESP32 reports differs from it, the footer shows `ESP32 UPDATE: SEE ALARMS` (blue). Stop the vacuum, open
the ALARMS screen and **hold** the knob: the hub serves the program files, the ESP32 downloads them, checks their
size and SHA-256, restarts and reports back (`ESP32 UPDATED`). The same from the Pi's shell:
`python3 tools/update_esp.py`. With `firmware: esp32_update: auto` in `config.yaml` the hub does it by itself when
the shop is idle.

What is updated is the program (`app.py`, `gates.py`). The small loader (`main.py`), the update code (`ota.py`) and
your `config.py` stay as they are, so a bad version can never lock you out: the new version runs on trial, and if it
crashes or does not reach the broker within three starts, the loader puts the previous one back. The calibration
(`cal.json`) and gate layout are kept.

**Its console, over Wi-Fi:** `python3 tools/esp_log.py` on the Pi shows the last 60 lines the controller printed and
then follows it live, like the USB REPL. `--restart` restarts the controller and shows its start. The lines are also
in the hub's log (`journalctl -u dust-control | grep esp32:`), and a crash of the controller's program appears there
after its automatic restart.

The very first time, the ESP32 needs one USB flash (`python firmware/flash.py controller`) — older firmware cannot
update itself; the footer says `ESP32: USB FLASH ONCE FOR UPDATES`. A USB flash still works at any time and clears
any half-finished update. Bench remotes are updated by USB only (`flash.py remote`).

