# Dust Control 3000 -- bench remote settings (MicroPython >= 1.27, ESP32-C3).
# Every remote runs the same main.py; copy this file to config.py and set STATION for each remote.
# firmware/flash.py --remote --station bench2 does that for you.

STATION = "bench1"              # this remote's bench: a name from the stations list in the hub's config.yaml

# MAC address of the gate controller (the big ESP32).  It prints it at boot and publishes it on MQTT topic
# dust/esp32/info.  With it the remote gets an acknowledgement and finds the Wi-Fi channel by itself.
# None = blind broadcast to everyone on every channel, without acknowledgement.
HUB_MAC = None                  # e.g. "34:85:18:aa:bb:cc"

BUTTON_PIN = 3                  # button between this pin and GND.  Only GPIO0..GPIO5 can wake the chip from sleep;
                                # avoid GPIO2 (a boot strapping pin).
LED_PIN = None                  # optional confirmation LED (with a resistor to GND), e.g. 10
LED_ACTIVE_LOW = False

POWER_BY_BUTTON = False         # True = battery variant without sleep: the button sits in the battery's plus lead and
                                # switches the power.  The remote sends right after booting; hold the button ~1 s,
                                # until the LED blinks.  BUTTON_PIN and DEEP_SLEEP are then ignored.
                                # Power: 3 cells (4.5 V) to the board's 5V pin, NOT to the BAT pads.
DEEP_SLEEP = True               # False = never sleep (for testing on USB or a mains supply)
AWAKE_AFTER_RESET_S = 10        # after power-up / RESET the remote stays awake this long before sleeping.
                                # That is the window for connecting over USB (mpremote) and uploading files.

CHANNELS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)   # Wi-Fi channels to search
TRIES_PER_CHANNEL = 2
