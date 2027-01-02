# Wiring

Three separate boxes talk over Wi-Fi only: the **hub** (Raspberry Pi with the screen), the **gate controller**
(ESP32 driving the servos) and the **Shelly plugs**. Only the gate controller has wires to the gates.

```text
 Shelly plugs ──Wi-Fi──┐
                       ├──> MQTT broker on the Pi <──> hub service ──> screen + knob
 gate controller ─Wi-Fi┘          (Mosquitto)
      │  servo cables
      └──> gates
 bench remotes ──ESP-NOW radio──> gate controller
```

Everything uses **2.4 GHz** Wi-Fi.

## Hub: Raspberry Pi + screen + encoder

Two ways: the **hub HAT** ([`pcb/hub-hat`](../pcb/hub-hat)) plugs onto the Pi and has connectors for everything
below, with filters on every input wire and an optional 5 V screw terminal. Or wire it by hand, as described here.

### With the hub HAT

| HAT connector | Plug in | Pi |
|---|---|---|
| LCD PH2.0 (or LCD 2.54) | the screen's cable as it comes: VCC GND DIN CLK CS DC RST BL | the same pins as below |
| ENCODER (JST XH, 5 pins) | GND S1 S2 KEY VCC, in the order of the encoder module's pins | GPIO5, 6, 13 |
| BUTTONS (JST XH, 4 pins) | UP, DOWN, ENTER, GND: buttons from each pin to GND | GPIO16, 20, 21 (`buttons:` in `config.yaml`) |
| HUB BUTTON (JST XH, 2 pins) | the 22 mm bench button | GPIO26 |
| 5V IN (screw terminal, optional) | a 5 V supply, + at the top | the Pi's 5 V rail through a fuse and an ideal diode |

Every input has a pull-up at the connector, 1 kΩ in series and a capacitor at the Pi pin, so a long or noisy wire
does not give false clicks. The screen and the panel parts run on 3.3 V from the Pi.

Power the Pi either through its micro-USB port, as before, or through 5V IN. The ideal diode stops the USB supply
from feeding back into the 5V IN terminal, but the Pi Zero has no such protection on its own USB socket: with both
connected, the higher of the two supplies powers the Pi and pushes a little current back into the other. A charger
does not mind; **a computer's USB port should not be connected while 5V IN is powered**.

### By hand

*Pin* is the physical pin of the 40-pin header, *GPIO* is the BCM number used in `config.yaml`. Pin 1 is at
the SD card end of the board, in the row towards the middle of the board (square pad on the back).

The hub enclosure leaves only 1.4 mm above the header pins, so Dupont plugs do not fit: solder the wires to the
**tips of the header pins**, lead them out sideways, and put heat-shrink on every joint (several of the pins used
are neighbours). About 10 cm of wire lets you open the box like a book.

### Screen (Waveshare 2.4" LCD Module)

| Screen | Raspberry Pi | Pin |
|---|---|---|
| VCC | 3.3 V | 1 |
| GND | GND | 6 |
| DIN | GPIO10 (MOSI) | 19 |
| CLK | GPIO11 (SCLK) | 23 |
| CS | GPIO8 (CE0) | 24 |
| DC | GPIO25 | 22 |
| RST | GPIO27 | 13 |
| BL | GPIO18 | 12 |

Power the screen from **3.3 V**. At 5 V its signal lines run at 5 V logic, which the Pi's GPIO does not tolerate.

### Encoder

| Encoder | Raspberry Pi | Pin |
|---|---|---|
| VCC | 3.3 V | 17 |
| GND | GND | 9 |
| S1 | GPIO5 | 29 |
| S2 | GPIO6 | 31 |
| KEY | GPIO13 | 33 |

VCC goes to **3.3 V** as well: the module has pull-up resistors to VCC. If turning works the wrong way round,
set `encoder.reverse: true` instead of swapping wires. `hub/tools/encoder_test.py` shows every pin change.

### Hub button (optional)

A normally-open push button between **GPIO26 (pin 37)** and **GND (pin 39)**, enabled with `hub_button` in
`config.yaml`. If presses get lost with an industrial button, add a 1 kΩ resistor from 3.3 V (pin 17) to GPIO26:
such contacts like a few mA of wetting current.

### Power

Micro-USB into the **PWR IN** port (the one farther from the SD card). The plug enters through the notch in the
bottom wall of the enclosure.

## Gate controller: ESP32

All parts sit on one 50 × 70 mm perfboard: the ESP32 DevKit in female headers, a 3-pin header per servo,
the power terminal and the capacitors.

```text
 left wall (USB window)                                    right wall
        +------------------------------------------------------+
  USB ->| [ ESP32 DevKit in female headers ]       [5 V        |
        |  USB socket flush with the left edge      terminal]  |
        |                                          (C 2200 uF) |
        |  ##  <- keep 4 mm free for the clamp             ##  |
        |                                                      |
        |  [G1] [G2] [G3] [G4] [G5]          [button terminal] |
        +------------------------------------------------------+
            servo cables leave through the slots in the bottom wall
```

### Power

```text
 5 V supply (+) ──┬───────────────► +5 V rail of the servos (middle pin of every servo header)
                  ├──|>|──────────► ESP32 VIN             (1N5819, band towards the ESP32)
                  ├──||── 2200 µF ─┐
                  └──||── 100 nF ──┤
 5 V supply (−) ──────────────────┴► GND: servo rail + ESP32 GND (common ground)
```

- The diode means that with only USB plugged in, the ESP32 runs but the servos do not draw from your computer.
- Make the +5 V and GND servo rails from wire of at least 0.75 mm², not from perfboard tracks.
- Never power servos from the ESP32's 3V3 or 5V pins.
- The servo supply and the ESP32 **must share ground**, even when the servos have their own supply.

### Servo signals

Each signal goes through a 330 Ω resistor. The pins are set in the hub's `config.yaml` (`gates:` → `pin`);
the example uses:

| Gate (example config) | ESP32 GPIO |
|---|---|
| bandsaw | 16 |
| drill_press | 17 |
| sander | 18 |
| bench1 | 19 |
| bench2 | 21 |

Allowed servo pins: **4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33**. Do not use GPIO 0, 2, 5, 12, 15
(they decide how the ESP32 boots), 1 and 3 (USB console), 6–11 (flash) or 34–39 (inputs only).

Servo header order: **signal / +5 V / GND**. Servo wire colours are usually orange or yellow (signal), red (+),
brown or black (GND) — check yours.

### Wired bench button (optional)

A button from any free GPIO (e.g. 25) to GND, set as `BUTTON_PIN` / `BUTTON_STATION` in the controller's
`config.py`. It does the same as a remote.

## Bench remote

ESP32-C3 SuperMini (or XIAO ESP32-C3) in `cad/remote_enclosure.py`.

```text
 3 × AAA (+) ──> microswitch COM      microswitch NO ──> board pin 5V
 3 × AAA (−) ──────────────────────────────────────────> board GND
```

This is the `POWER_BY_BUTTON = True` variant: the button switches the battery, so the remote draws nothing at
rest. Connect to the **5V** pin, never to the BAT pads (they expect a single Li-ion cell).

The deep-sleep variant (`POWER_BY_BUTTON = False`) instead keeps the board powered and wires the button between
`BUTTON_PIN` (default GPIO3) and GND; only GPIO0–GPIO5 can wake the chip.

An optional LED with a resistor to GND on `LED_PIN` blinks once when the controller confirmed the press and three
times when it did not.

## Shelly plugs

No wiring: machine → Shelly Plug PM Gen3 → wall socket. The plug only measures; it does not switch the machine.
The optional Shelly Plug S Gen3 with a relay switches the vacuum. Their MQTT settings are in the
[tutorial](tutorial.md#10-shelly-plugs).
