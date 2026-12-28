#!/usr/bin/env python3
"""Dust Control 3000 -- install the firmware on an ESP32 (Windows / Linux / macOS).

Run it on your computer with the board connected over USB:

    python firmware/flash.py controller                       gate controller (ESP32): config.py + the program
    python firmware/flash.py controller --firmware FILE.bin   new board: erase it, write MicroPython, then the program
    python firmware/flash.py remote --station bench2          bench remote (ESP32-C3), for the bench named bench2
    python firmware/flash.py remote --station bench2 --hub-mac 34:85:18:aa:bb:cc
    python firmware/flash.py controller --port COM5           pick the port if the script cannot find it

The first time you flash the controller the script asks for your Wi-Fi and the hub's address and broker
password, and writes firmware/gate-controller/config.py (it stays on your computer, out of git).

MicroPython downloads: https://micropython.org/download/ESP32_GENERIC/ (controller)
                       https://micropython.org/download/ESP32_GENERIC_C3/ (remote)
"""
import argparse
import getpass
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TARGETS = {
    # folder, files, MicroPython address, needs the MQTT library
    # main.py (the loader) goes last: until it is there the old program keeps running
    "controller": ("gate-controller", ["config.py", "gates.py", "ota.py", "app.py", "main.py"], "0x1000", True),
    "remote": ("remote", ["config.py", "main.py"], "0x0", False),
}
PLACEHOLDERS = ("CHANGE_ME", "YOUR_WIFI", "YOUR_WIFI_PASSWORD")
# run on the board after a USB flash: no update on trial, no backups or half-downloaded files from Wi-Fi updates
CLEAR_OTA = ("import os\n"
             "for f in ('ota.json', 'app.py.bak', 'gates.py.bak', 'app.py.new', 'gates.py.new'):\n"
             "    try:\n"
             "        os.remove(f)\n"
             "    except OSError:\n"
             "        pass\n")


def run(cmd, check=True, quiet=False):
    """Run a command.  Returns (exit code, output)."""
    if not quiet:
        print("  > " + " ".join(cmd))
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode != 0 and check:
        print(p.stdout)
        sys.exit("ERROR: the command failed (see above).")
    return p.returncode, p.stdout


def py(*args):
    return [sys.executable, "-m"] + list(args)


def ensure(module, package):
    code, _ = run(py(module, "--help"), check=False, quiet=True)
    if code != 0:
        print("Installing %s..." % package)
        run(py("pip", "install", package))


def find_port():
    try:
        from serial.tools import list_ports
    except ImportError:
        return None, []
    ports = [p for p in list_ports.comports() if p.vid is not None]         # USB devices only
    names = ["%s  (%s)" % (p.device, p.description) for p in ports]
    return (ports[0].device if len(ports) == 1 else None), names


def set_value(text, key, value):
    """Replace the value of `KEY = ...` in a config.py text, keeping the trailing comment."""
    new, n = re.subn(r'(?m)^(%s\s*=\s*)("[^"]*"|None|\S+)' % re.escape(key),
                     lambda m: m.group(1) + value, text, count=1)
    if n != 1:
        sys.exit("ERROR: %s not found in config.example.py" % key)
    return new


def quoted(value):
    return '"%s"' % value.replace("\\", "\\\\").replace('"', '\\"')


def ask(prompt, secret=False):
    while True:
        value = (getpass.getpass(prompt + ": ") if secret else input(prompt + ": ")).strip()
        if value:
            return value


def controller_config(folder):
    """Make sure gate-controller/config.py exists and is filled in; create it interactively if needed."""
    path = os.path.join(folder, "config.py")
    if not os.path.isfile(path):
        print("No config.py yet -- let's create it (it stays on this computer, never in git).")
        text = open(os.path.join(folder, "config.example.py"), encoding="utf-8").read()
        text = set_value(text, "WIFI_SSID", quoted(ask("Wi-Fi network name (2.4 GHz)")))
        text = set_value(text, "WIFI_PASS", quoted(ask("Wi-Fi password", secret=True)))
        text = set_value(text, "MQTT_HOST", quoted(ask("Raspberry Pi hub IP address (install.sh printed it)")))
        text = set_value(text, "MQTT_PASS", quoted(ask("Broker password (the one you chose in install.sh)", secret=True)))
        open(path, "w", encoding="utf-8", newline="\n").write(text)
        print("Saved %s" % path)
    todo = [w for w in PLACEHOLDERS if '"%s"' % w in open(path, encoding="utf-8").read()]
    if todo:
        sys.exit("ERROR: %s still contains placeholder values (%s).  Fill in your details and run again."
                 % (path, ", ".join(todo)))
    return path


def remote_config(folder, station, hub_mac):
    """config.py for one remote: the example with STATION (and HUB_MAC) filled in.
    Without --station an existing remote/config.py is used as it is."""
    path = os.path.join(folder, "config.py")
    if station is None and os.path.isfile(path):
        return path
    text = open(os.path.join(folder, "config.example.py"), encoding="utf-8").read()
    if station is not None:
        if not re.fullmatch(r"[A-Za-z0-9_\-]+", station):
            sys.exit("ERROR: --station must be a plain name such as bench2")
        text = set_value(text, "STATION", quoted(station))
    if hub_mac:
        if not re.fullmatch(r"([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", hub_mac):
            sys.exit("ERROR: --hub-mac must look like 34:85:18:aa:bb:cc")
        text = set_value(text, "HUB_MAC", quoted(hub_mac.lower().replace("-", ":")))
    tmp = os.path.join(tempfile.mkdtemp(prefix="dc3k-remote-"), "config.py")
    open(tmp, "w", encoding="utf-8", newline="\n").write(text)
    return tmp


def copy_files(port, paths, tries=3):
    """mpremote sometimes cannot interrupt the running program in time -- trying again helps."""
    cmd = py("mpremote", "connect", port, "cp") + list(paths) + [":"]
    out = ""
    for attempt in range(1, tries + 1):
        code, out = run(cmd, check=False)
        if code == 0:
            return True
        print("    attempt %d/%d failed%s" % (attempt, tries, ", retrying" if attempt < tries else ""))
        time.sleep(1.5)
    print(out)
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="Install Dust Control 3000 firmware on an ESP32")
    ap.add_argument("target", choices=sorted(TARGETS), help="controller = gate controller, remote = bench remote")
    ap.add_argument("--port", help="serial port, e.g. COM5 or /dev/ttyUSB0")
    ap.add_argument("--firmware", help="MicroPython .bin: erase the board and write it before the program")
    ap.add_argument("--station", help="remote only: bench name from the hub's config.yaml, e.g. bench2")
    ap.add_argument("--hub-mac", help="remote only: MAC address of the gate controller (dust/esp32/info)")
    args = ap.parse_args(argv)
    sub, files, fw_addr, need_mqtt = TARGETS[args.target]
    folder = os.path.join(HERE, sub)
    if args.target == "controller":
        if args.station or args.hub_mac:
            sys.exit("ERROR: --station and --hub-mac are for the remote")
        cfg = controller_config(folder)
    else:
        cfg = remote_config(folder, args.station, args.hub_mac)
    paths = [cfg] + [os.path.join(folder, f) for f in files if f != "config.py"]
    for p in paths:
        if not os.path.isfile(p):
            sys.exit("ERROR: missing file %s" % p)

    print("1. Tools")
    ensure("mpremote", "mpremote")
    if args.firmware:
        ensure("esptool", "esptool")

    print("2. Port")
    port = args.port
    if not port:
        port, names = find_port()
        if not port:
            if names:
                print("Found several USB devices:\n   " + "\n   ".join(names))
                sys.exit("Pick one:  python firmware/flash.py %s --port NAME" % args.target)
            sys.exit("ERROR: no board found.  Check the USB cable (it must carry data) and the CP210x / CH340 driver,\n"
                     "       or give the port:  python firmware/flash.py %s --port COM5" % args.target)
    print("  " + port)

    step = 3
    if args.firmware:
        if not os.path.isfile(args.firmware):
            sys.exit("ERROR: no such file %s" % args.firmware)
        print("3. MicroPython (erasing and writing takes about a minute)")
        print("   If it stops at 'Connecting....', hold the BOOT button on the board.")
        run(py("esptool", "--port", port, "erase_flash"))
        run(py("esptool", "--port", port, "--baud", "460800", "write_flash", fw_addr, args.firmware))
        time.sleep(2.0)
        step = 4

    print("%d. Program (%s)" % (step, ", ".join(files)))
    if not copy_files(port, paths):
        sys.exit("ERROR: could not upload the files.  Unplug and replug the board, close other programs using the port\n"
                 "       (e.g. an open REPL) and try again.  Remote: press RESET and run the script within 10 s.")

    if args.target == "controller":     # a USB flash is the known-good version: forget any update on trial
        run(py("mpremote", "connect", port, "exec", CLEAR_OTA), check=False, quiet=True)
    if need_mqtt:
        code, _ = run(py("mpremote", "connect", port, "exec", "import umqtt.simple"), check=False, quiet=True)
        if code != 0:
            print("   Installing the MQTT library (umqtt.simple)...")
            run(py("mpremote", "connect", port, "mip", "install", "umqtt.simple"))

    run(py("mpremote", "connect", port, "reset"), check=False)
    print("\nDone.  The board is starting the new program.")
    print("Watch its output:   %s -m mpremote connect %s repl   (exit: Ctrl+])"
          % (os.path.basename(sys.executable), port))
    if args.target == "controller":
        print("After a few seconds the hub screen should show:  ESP OK  MQTT OK")
        print("The console also prints the controller's MAC address: give it to the remotes with --hub-mac.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
