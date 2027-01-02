#!/usr/bin/env bash
# Dust Control 3000 -- hub installer for the Raspberry Pi (Raspberry Pi OS Lite, Bookworm or newer).
#
# One line on a fresh Pi (clones the repository to ~/dustcontrol3000 and runs this script from there):
#   curl -sSL https://raw.githubusercontent.com/mstaniszczak/dustcontrol3000/main/hub/install.sh | bash
# Or from a copy of the repository:
#   cd ~/dustcontrol3000/hub && bash install.sh
#
# Safe to run again: it skips whatever is already done.
#   bash install.sh --new-password     set a new MQTT broker password
#   bash install.sh --no-start         install, but do not start the service
#   bash install.sh --update           pull the latest version from GitHub and restart the service
set -euo pipefail

REPO_URL="${DC3K_REPO:-https://github.com/mstaniszczak/dustcontrol3000.git}"
NEW_PASSWORD=0
START=1
UPDATE=0
for arg in "$@"; do
    case "$arg" in
        --new-password) NEW_PASSWORD=1 ;;
        --no-start) START=0 ;;
        --update) UPDATE=1 ;;
        -h|--help) sed -n '2,13p' "${BASH_SOURCE[0]:-$0}"; exit 0 ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done

say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
fail() { printf '\n\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || fail "run this as your normal user (no sudo); the script asks for sudo where it needs it"
command -v apt-get >/dev/null || fail "this is not Raspberry Pi OS / Debian (no apt-get)"

# ---- bootstrap: piped from curl, or run outside the repository -> clone it and run the real copy
SELF="${BASH_SOURCE[0]:-}"
DIR=""
if [ -n "$SELF" ] && [ -f "$SELF" ]; then
    DIR="$(cd "$(dirname "$SELF")" && pwd)"
fi
if [ -z "$DIR" ] || [ ! -d "$DIR/dustcontrol" ]; then
    say "Getting Dust Control 3000"
    sudo apt-get update
    sudo apt-get install -y git
    TARGET="$HOME/dustcontrol3000"
    if [ -d "$TARGET/.git" ]; then
        git -C "$TARGET" pull --ff-only
    else
        git clone "$REPO_URL" "$TARGET"
    fi
    exec bash "$TARGET/hub/install.sh" "$@" < /dev/tty
fi

USER_NAME="$(id -un)"
CONFIG="$DIR/config.yaml"
PASSWD_FILE=/etc/mosquitto/passwd
MQTT_USER=dust

if [ "$UPDATE" -eq 1 ]; then
    say "Update"
    git -C "$DIR/.." pull --ff-only || fail "git pull failed (local changes?  see: git -C $DIR/.. status)"
    sudo systemctl restart dust-control
    echo "Updated and restarted.  Log: journalctl -u dust-control -f"
    exit 0
fi

say "1/7  System packages"
sudo apt-get update
sudo apt-get install -y python3-yaml python3-numpy python3-pil python3-spidev python3-gpiozero \
    python3-lgpio python3-paho-mqtt fonts-dejavu-core mosquitto mosquitto-clients

say "2/7  SPI for the screen"
if command -v raspi-config >/dev/null; then
    sudo raspi-config nonint do_spi 0
    echo "SPI enabled."
else
    echo "No raspi-config (not a Raspberry Pi?) -- skipped.  The screen needs SPI."
fi

say "3/7  config.yaml"
if [ -f "$CONFIG" ]; then
    echo "Keeping your existing $CONFIG"
else
    cp "$DIR/config.example.yaml" "$CONFIG"
    echo "Created $CONFIG from config.example.yaml -- edit it to match your machines and gates."
fi

say "4/7  MQTT broker (Mosquitto)"
have_user=0
if sudo test -f "$PASSWD_FILE" && sudo grep -q "^${MQTT_USER}:" "$PASSWD_FILE"; then
    have_user=1
fi
MQTT_PASS=""
if [ "$have_user" -eq 0 ] || [ "$NEW_PASSWORD" -eq 1 ]; then
    echo "Choose a broker password.  You will enter the same password for the ESP32 and in the Shelly plugs."
    while :; do
        read -r -s -p "Broker password: " MQTT_PASS; echo
        read -r -s -p "Repeat:          " again; echo
        [ -n "$MQTT_PASS" ] || { echo "The password cannot be empty."; continue; }
        [ "$MQTT_PASS" = "$again" ] && break
        echo "The passwords differ, try again."
    done
    sudo touch "$PASSWD_FILE"
    sudo mosquitto_passwd -b "$PASSWD_FILE" "$MQTT_USER" "$MQTT_PASS"
else
    echo "User '$MQTT_USER' already exists in the broker -- password unchanged (--new-password sets a new one)."
fi
sudo chown mosquitto:mosquitto "$PASSWD_FILE"
sudo chmod 600 "$PASSWD_FILE"
printf 'listener 1883\nallow_anonymous false\npassword_file %s\n' "$PASSWD_FILE" | sudo tee /etc/mosquitto/conf.d/dust.conf >/dev/null
sudo systemctl enable mosquitto >/dev/null 2>&1 || true
sudo systemctl restart mosquitto
sleep 1
systemctl is-active --quiet mosquitto || fail "Mosquitto did not start.  See: sudo journalctl -u mosquitto -n 20 --no-pager"
echo "Broker running."

say "5/7  Broker password in config.yaml"
if [ -n "$MQTT_PASS" ]; then
    MQTT_PASS="$MQTT_PASS" python3 - "$CONFIG" <<'PY'
import json, os, re, sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
# first "password:" line (the mqtt section); json.dumps gives a valid quoted YAML string
new, n = re.subn(r'(?m)^(\s+password:\s*)("[^"]*"|\S*)', lambda m: m.group(1) + json.dumps(os.environ["MQTT_PASS"]), text, count=1)
if n != 1:
    sys.exit("no 'password:' line found in config.yaml -- enter the password in the mqtt section by hand")
open(path, "w", encoding="utf-8").write(new)
print("Password written to config.yaml.")
PY
elif grep -q 'CHANGE_ME' "$CONFIG"; then
    echo "WARNING: config.yaml still has the password CHANGE_ME.  Enter yours (nano $CONFIG) or run:"
    echo "         bash install.sh --new-password"
else
    echo "Unchanged."
fi

say "6/7  Checking config.yaml"
( cd "$DIR" && python3 - "$CONFIG" <<'PY' ) || fail "config.yaml has an error (see above).  Fix it: nano $CONFIG  and run the script again."
import sys
from dustcontrol import config
try:
    cfg = config.load(sys.argv[1])
except (OSError, config.ConfigError) as exc:
    sys.exit("config.yaml: %s" % exc)
todo = [m.label for m in cfg.machines.values() if not m.configured]
print("config.yaml is fine: %d gates, %d machines, %d benches." % (len(cfg.gates), len(cfg.machines), len(cfg.stations)))
if todo:
    print("Machines without power thresholds (ignored until you set them): " + ", ".join(todo))
PY

say "7/7  System service"
UNIT=/etc/systemd/system/dust-control.service
sudo tee "$UNIT" >/dev/null <<UNIT_EOF
[Unit]
Description=Dust Control 3000
After=network-online.target mosquitto.service
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 -m dustcontrol --config $CONFIG
Restart=always
RestartSec=3
# lets the web page use port 80 (web.port in config.yaml) without running as root; nothing else
AmbientCapabilities=CAP_NET_BIND_SERVICE

[Install]
WantedBy=multi-user.target
UNIT_EOF
sudo systemctl daemon-reload
sudo systemctl enable dust-control >/dev/null 2>&1
if [ "$START" -eq 1 ]; then
    sudo systemctl restart dust-control
    sleep 4
    if systemctl is-active --quiet dust-control; then
        echo "Service running."
    else
        echo "The service did not stay up.  Last log lines:"
        sudo journalctl -u dust-control -n 15 --no-pager || true
        fail "the dust-control service did not start"
    fi
else
    echo "Service installed but not started (--no-start).  Start it: sudo systemctl start dust-control"
fi

IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
ADDR="${IP:-<the Pi address>}"
WEB_PORT="$(cd "$DIR" && python3 -c 'import sys; from dustcontrol import config; print(config.load(sys.argv[1]).web["port"])' "$CONFIG" 2>/dev/null || echo 8080)"
case "$WEB_PORT" in 0) WEB_URL="off (web.port: 0)" ;; 80) WEB_URL="http://$ADDR" ;; *) WEB_URL="http://$ADDR:$WEB_PORT" ;; esac
say "Done"
cat <<DONE_EOF
Address of this Raspberry Pi: $ADDR
Give the Pi a fixed address in your router (DHCP reservation), so the ESP32 and the plugs always find it.

Next steps (docs/tutorial.md has the details):
  1. ESP32 gate controller, on your computer:   python firmware/flash.py controller
     It asks for your Wi-Fi, this address ($ADDR) and the broker password.
  2. Shelly plugs: Settings -> MQTT, server $ADDR:1883, user $MQTT_USER, the broker password,
     MQTT prefix = the "shelly" field of the machine in config.yaml.
  3. Gates: on the hub hold the knob (MANUAL), select a gate and hold again (CALIBRATE).

Web page for phones: $WEB_URL   (set web.pin in config.yaml to control from it)

Useful:
  journalctl -u dust-control -f          live log
  sudo systemctl restart dust-control    after editing config.yaml
  nano $CONFIG
  bash $DIR/install.sh --update          get the latest version
  python3 $DIR/tools/update_esp.py       then update the ESP32 over Wi-Fi (or hold the knob on ALARMS)
  python3 $DIR/tools/esp_log.py          the ESP32's console over Wi-Fi
DONE_EOF
