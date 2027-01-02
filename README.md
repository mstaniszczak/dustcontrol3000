<p align="center">
  <img src="docs/img/logo.svg" alt="Dust Control 3000" width="640">
</p>

<p align="center">
  <b>Automatic dust extraction for a small workshop.</b><br>
  Switch on a machine — its blast gate opens, the others close, the vacuum starts.
</p>

<p align="center">
  <a href="https://github.com/mstaniszczak/dustcontrol3000/actions/workflows/tests.yml"><img src="https://github.com/mstaniszczak/dustcontrol3000/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
</p>

<p align="center">
  <img src="docs/img/screen_auto_machine.png" width="300" alt="a machine running">
  <img src="docs/img/screen_manual.png" width="300" alt="manual mode">
  <img src="docs/img/screen_statistics.png" width="300" alt="statistics">
</p>

Dust Control 3000 is an open-source system for running one shop vacuum or dust extractor across several machines
and benches. Plug meters notice when a machine starts, 3D-printed servo blast gates route the airflow to it, and a
small wall panel shows what is going on. Everything — gate designs, firmware, hub software and enclosures — is in
this repository, parametric and tested, so you can adapt it to your own shop.

## Features

- **Hands-free:** a Shelly plug meter on each machine detects when it runs; its gate opens, the rest close, the
  vacuum starts once the gates have moved, and keeps running for a few seconds after the machine stops.
- **Benches too:** a battery remote (or a button on the panel) switches extraction for hand work.
- **Four printable gate types** for 50–110 mm drain pipe: butterfly (MG90S), slide, open slide and pivot (DS3218).
  Parametric CadQuery generators with self-tests; ready STL files included. No supports needed.
- **Safe by design:** gates always open before others close, servos move one at a time, "all closed" never
  happens, the vacuum waits for the gates to confirm their position.
- **Wall panel** with a 2.4" screen and one knob: status, live power, manual mode, alarms, servo calibration and
  energy statistics. The same on your phone: a web page on the local network, with a PIN.
- **Easy setup:** one-line installer for the Raspberry Pi, a flashing script for the ESP32 that asks for your
  Wi-Fi, and all shop settings — machines, gates, pins — in one YAML file.
- **USB once:** after the first flash the gate controller is updated over Wi-Fi from the hub (hold the knob on the
  ALARMS screen), with checksums and automatic rollback, and its console is readable over Wi-Fi too, so it can
  stay in its box.
- **Circuit boards included:** KiCad HATs for the ESP32 and for the Raspberry Pi, with Gerbers ready to order, so
  there is no perfboard to wire. [See them below](#circuit-boards).
- **Magnetic nozzles for the bench hose:** change the nozzle with one hand, or park one in a bench dog hole.
  [See them below](#magnetic-hose-tools).
- **Open protocol:** everything talks MQTT, so Home Assistant or Node-RED can watch and control it.

## How it works

```text
 machine ── Shelly Plug PM ──Wi-Fi──┐
                                    ├──> Raspberry Pi hub (MQTT broker, logic, screen, statistics)
 gate controller (ESP32) ──Wi-Fi────┘                │
      │ servo cables                                  └──> vacuum (manual, or a Shelly relay plug)
      └──> gates            bench remotes ──radio──> gate controller
```

| Part | Hardware | Code |
|---|---|---|
| Hub | Raspberry Pi Zero W / Zero 2 W, Waveshare 2.4" LCD, rotary encoder (wired straight to the Pi, or through the [hub HAT](pcb/hub-hat)) | [`hub/`](hub) (Python) |
| Gate controller | ESP32 DevKit on a perfboard or on the [HAT](pcb/gate-controller-hat) (15 outputs, push-in terminals), 5 V supply | [`firmware/gate-controller/`](firmware/gate-controller) (MicroPython) |
| Gates | MG90S or DS3218MG servos, printed parts, TPU cord gaskets | [`cad/`](cad), [`stl/`](stl) |
| Machine detection | Shelly Plug PM Gen3, one per machine | — |
| Bench remote (optional) | ESP32-C3 SuperMini, microswitch, 3 × AAA | [`firmware/remote/`](firmware/remote) |

More in [docs/architecture.md](docs/architecture.md).

## Circuit boards

Both boards are optional: everything can also be wired by hand. Each folder has the KiCad project, the schematic as
PDF, Gerbers to upload to a board maker, and a parts list with order codes.

Rather not solder? Both also come as a version that JLCPCB can deliver assembled, with the parts list and part
positions ready to upload: [gate controller](pcb/gate-controller-hat-jlc), [hub](pcb/hub-hat-jlc).

<table>
  <tr>
    <td width="50%" align="center"><a href="pcb/gate-controller-hat"><img src="pcb/gate-controller-hat/render_top.png" alt="gate controller HAT"></a></td>
    <td width="50%" align="center"><a href="pcb/hub-hat"><img src="pcb/hub-hat/render_top.png" alt="hub HAT"></a></td>
  </tr>
  <tr>
    <td valign="top"><b><a href="pcb/gate-controller-hat">Gate controller HAT</a></b> for a 30-pin ESP32 DevKit, 100 × 68 mm.<br>
      15 servo outputs on push-in terminals, each marked with its GPIO number. Resettable fuse and reverse polarity
      protection on the servo supply, supply voltage measurement, and a separate or shared supply for the ESP32.</td>
    <td valign="top"><b><a href="pcb/hub-hat">Hub HAT</a></b> for a Raspberry Pi Zero, 65 × 40 mm.<br>
      Plug-in connectors for the screen, the knob, up / down / enter buttons and the bench button, with a filter on every
      input against false clicks. Optional 5 V screw terminal. It has its own
      <a href="cad/hub_hat_enclosure.py">printed wall panel</a>.</td>
  </tr>
</table>

## Magnetic hose tools

A coupler stays on the end of the flexible hose over the bench, and the nozzles snap onto it with magnets. Tilt a
nozzle and it comes off.

<table>
  <tr>
    <td width="50%"><img src="docs/img/magnetic_tools.png" alt="coupler, three nozzles, centring ring and bench dogs"></td>
    <td width="50%"><img src="docs/img/magnetic_bench_nozzle.png" alt="wide nozzle on a bench with dog holes"></td>
  </tr>
</table>

- **Flat nozzle** with a round handle, **crevice nozzle** for narrow gaps, and a **wide bench nozzle** (150 × 20 mm
  mouth) that lies on the bench top and is held by a bench dog with an O-ring.
- Bench dogs for 19 and 20 mm holes are included; the generator makes any size from 12 to 35 mm.
- The STL files fit a hose of 50 mm inside diameter; one option makes the set for another hose:
  `python cad/magnetic_tools.py --hose 40`.
- The magnets go in from the back of the flange, so they cannot pull themselves out. No supports needed.

There are also snap-in **wall clips** for 1 to 5 network cables, which make good servo cables. They stick on with
double-sided tape.

<p align="center"><img src="docs/img/cable_clips.png" width="600" alt="cable clips for one to five cables"></p>

Printing and assembly: [docs/printing.md](docs/printing.md#extras).

## Quick start

1. **Plan** your gates and collect the parts: [docs/bom.md](docs/bom.md).
2. **Print** the test pieces, then the gates and enclosures: [docs/printing.md](docs/printing.md).
3. **Wire** the hub and the gate controller: [docs/wiring.md](docs/wiring.md).
4. **Install the hub** on a Raspberry Pi with Raspberry Pi OS Lite:
   ```bash
   curl -sSL https://raw.githubusercontent.com/mstaniszczak/dustcontrol3000/main/hub/install.sh | bash
   ```
   Then describe your machines and gates in `~/dustcontrol3000/hub/config.yaml`.
5. **Flash the gate controller** from your computer (it asks for your Wi-Fi and the hub's address):
   ```bash
   python firmware/flash.py controller --firmware ESP32_GENERIC-xxxx.bin
   ```
6. **Connect the plugs, set the power thresholds, calibrate the gates** from the panel.

The full walk-through is the [build tutorial](docs/tutorial.md).

## Documentation

| | |
|---|---|
| [Build tutorial](docs/tutorial.md) | from planning to the first automatic start, with troubleshooting |
| [Bill of materials](docs/bom.md) | every part, per hub, controller, gate and remote |
| [Printing](docs/printing.md) | print list, orientations, test pieces, changing the parts |
| [Wiring](docs/wiring.md) | pinouts for the hub, the controller, servos and remotes |
| [Using the hub](docs/operation.md) | modes, calibration, alarms, statistics |
| [Configuration](docs/configuration.md) | every setting in `config.yaml` and the firmware |
| [How it works](docs/architecture.md) | design, rules, MQTT topics, tests |

## Repository layout

```text
hub/                    Raspberry Pi service (dustcontrol/), install.sh, config.example.yaml, tools/, tests/
firmware/
  gate-controller/      ESP32 MicroPython: servo control, MQTT, remote receiver, Wi-Fi updates (ota.py)
  remote/               ESP32-C3 bench remote
  flash.py              uploads MicroPython and the program, creates config.py
  tests/                firmware tests on fake MicroPython
cad/                    CadQuery generators with self-tests; build_all.py rebuilds every STL
stl/                    ready-to-print parts (50 mm gates, 110 mm slide gate, enclosures, hose tools, test pieces)
pcb/gate-controller-hat/  KiCad project of the ESP32 HAT: schematic, PCB, Gerbers, BOM
pcb/hub-hat/            KiCad project of the Raspberry Pi Zero HAT: display, encoder, buttons, 5 V input
pcb/*-jlc/              the same two boards prepared for assembly at JLCPCB
docs/                   documentation and pictures
```

## Development

```bash
pip install -r hub/requirements.txt
cd hub && python -m unittest discover -s tests            # hub: 67 tests on a fake MQTT bus
python -m unittest discover -s firmware/tests             # firmware: 22 tests
python hub/tools/render_screens.py                        # screen pictures from the real UI code
cad\setup_venv.bat   or   bash cad/setup_venv.sh                # .venv with CadQuery for cad/
.venv/bin/python cad/build_all.py                         # Windows: .venv\Scripts\python
```

Run the hub on a PC without hardware: `cd hub && python -m dustcontrol --config config.example.yaml --sim --png frame.png`
writes every screen frame to `frame.png` (without a broker it shows `MQTT --`).

## Safety

- The system switches a **vacuum**, not your machines: Shelly Plug PM plugs only measure. Check that each plug is
  rated for its machine; motors draw a large inrush current.
- With automatic start the vacuum can start at any time. Do not reach into gates or open clean-out caps with the
  vacuum powered.
- Fine wood dust is a health hazard and, in large amounts, a fire risk. This system routes air; it does not
  replace a proper filter, and it is not certified for anything. Use it at your own risk.

## Status

Built and running on real hardware with 50 mm drain pipe: the hub, the gate controller, butterfly gates,
calibration from the panel, Shelly power detection and vacuum switching. The butterfly gates do not seal completely
when closed; the pivot gate does (the vacuum pulls its plate onto the seal). The open slide gate, the 110 mm slide
gate and the battery remote pass their self-tests and simulations but have not been built yet. The same goes for the
two circuit boards, the magnetic hose tools and the cable clips: they are new designs, the pictures above are
renders. Reports, photos of your build and pull requests are welcome.

## License

[MIT](LICENSE) — use it, change it, build it, sell it; keep the copyright notice.
