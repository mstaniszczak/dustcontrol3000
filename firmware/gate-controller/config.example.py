# Dust Control 3000 -- gate controller settings (ESP32, MicroPython).
# Copy this file to config.py, fill in your Wi-Fi and broker details, and upload it with firmware/flash.py.
# config.py holds passwords: it is listed in .gitignore and never goes into the repository.

WIFI_SSID = "YOUR_WIFI"
WIFI_PASS = "YOUR_WIFI_PASSWORD"

MQTT_HOST = "192.168.1.50"      # IP address of the Raspberry Pi hub (install.sh prints it); give the Pi a fixed address
MQTT_PORT = 1883
MQTT_USER = "dust"
MQTT_PASS = "CHANGE_ME"         # the broker password you chose when running install.sh
MQTT_CLIENT_ID = "dust-esp32"

# Fallback gate list, used only until the hub sends its own (the gates: list in the hub's config.yaml wins).
# pin = GPIO of the servo signal; open_us / closed_us = servo pulse in microseconds, None = not calibrated
# (such a gate is never moved).  Calibration done from the hub screen is stored on the ESP32 in cal.json and
# takes priority over these values.
GATES = {
    "bandsaw":     {"pin": 16, "open_us": None, "closed_us": None},
    "drill_press": {"pin": 17, "open_us": None, "closed_us": None},
    "sander":      {"pin": 18, "open_us": None, "closed_us": None},
    "bench1":      {"pin": 19, "open_us": None, "closed_us": None},
    "bench2":      {"pin": 21, "open_us": None, "closed_us": None},
}
GATE_ORDER = ["bandsaw", "drill_press", "sander", "bench1", "bench2"]
DEFAULT_GATE = "bench1"         # open when nothing else is wanted

PULSE_MIN_US = 500              # hard safety limits for every pulse
PULSE_MAX_US = 2500
STEP_US = 12                    # pulse change per movement step (smaller = slower, gentler)
STEP_MS = 10                    # time between steps
HOLD_MS = 350                   # the servo keeps holding this long after arriving, then its signal is cut
BOOT_MOVE_MS = 900              # time allowed for the first move after boot (position unknown)

# Bench buttons and remotes.  Every press reaches the hub as MQTT topic dust/button/<station>.
BUTTON_PIN = None               # e.g. 25 for a wired button to GND at the ESP32; None = no button
BUTTON_STATION = "bench1"       # which bench the wired button belongs to
ESPNOW = True                   # receive ESP-NOW remotes
# A remote sends b"DC3K:<station>:<token>", e.g. b"DC3K:bench2:a3f1".  An old b"DC3K:press" means REMOTE_DEFAULT_STATION.
REMOTE_DEFAULT_STATION = "bench1"
REMOTE_MACS = []                # e.g. [b"\x34\x85\x18\xaa\xbb\xcc"]; empty list = accept any sender
REMOTE_STATION_BY_MAC = {}      # optional: {b"\x34\x85\x18\xaa\xbb\xcc": "bench2"} -- the MAC decides the bench
USE_WDT = True                  # watchdog: restart if the main loop stalls for more than 60 s
