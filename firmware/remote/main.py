# Dust Control 3000 -- bench remote (MicroPython >= 1.27, ESP32-C3, e.g. ESP32-C3 SuperMini or Seeed XIAO ESP32-C3).
#
# One button.  A press wakes the chip and the remote sends an ESP-NOW packet
#   b"DC3K:<station>:<token>"      e.g. b"DC3K:bench2:a3f1"
# to the gate controller (ESP32), which passes it to the hub as dust/button/<station>.
# The token is random for every press: the controller uses it to drop repeats of the same packet.
# Then the remote goes back to deep sleep until the next press.
#
# Battery variant without sleep (config.POWER_BY_BUTTON = True, AA / AAA cells): the button switches the power.
# The board boots, sends one packet right away and waits for the released button to cut the power.
# Hold the button for about a second, until the LED blinks.  Zero current at rest.
#
# LED (if fitted): 1 blink = the controller confirmed, 3 quick blinks = no confirmation.
import binascii
import os
import time

import machine
import network

import config

try:
    import esp32
except ImportError:                     # pragma: no cover
    esp32 = None
import espnow

MAGIC = b"DC3K"
BROADCAST = b"\xff" * 6
DEBOUNCE_MS = 40
LOCKOUT_MS = 400                        # shortest time between two presses
CHANNEL_FILE = "channel.txt"            # last good Wi-Fi channel; survives a power cut


def parse_mac(text):
    """ "34:85:18:aa:bb:cc" -> bytes;  None -> None."""
    if text is None:
        return None
    if isinstance(text, (bytes, bytearray)):
        mac = bytes(text)
    else:
        mac = binascii.unhexlify(str(text).replace(":", "").replace("-", "").strip())
    if len(mac) != 6:
        raise ValueError("HUB_MAC: a MAC address has 6 bytes")
    return mac


def make_payload(station, token=None):
    if token is None:
        token = binascii.hexlify(os.urandom(2))
    return MAGIC + b":" + station.encode() + b":" + token


def channel_order(channels, first):
    """The remembered channel goes first, then the others in order."""
    order = [ch for ch in channels if ch == first]
    order += [ch for ch in channels if ch != first]
    return order


class Led:
    def __init__(self, pin, active_low):
        self.on_value = 0 if active_low else 1
        self.pin = None
        if pin is not None:
            self.pin = machine.Pin(pin, machine.Pin.OUT, value=1 - self.on_value)

    def set(self, on):
        if self.pin is not None:
            self.pin.value(self.on_value if on else 1 - self.on_value)

    def blink(self, count, on_ms, off_ms):
        for _ in range(count):
            self.set(True)
            time.sleep_ms(on_ms)
            self.set(False)
            time.sleep_ms(off_ms)


class Remote:
    def __init__(self):
        self.hub = parse_mac(config.HUB_MAC)
        self.led = Led(config.LED_PIN, config.LED_ACTIVE_LOW)
        self.button = machine.Pin(config.BUTTON_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
        self.rtc = machine.RTC()
        self.sta = None
        self.now = None

    # ------------------------------------------------------------ radio
    def radio_start(self):
        if self.now is not None:
            return
        self.sta = network.WLAN(network.STA_IF)
        self.sta.active(True)
        try:
            self.sta.disconnect()       # the remote never joins the network, it only uses the radio
        except OSError:
            pass
        self.now = espnow.ESPNow()
        self.now.active(True)
        try:
            self.now.add_peer(self.hub if self.hub is not None else BROADCAST)
        except OSError:
            pass                        # already added

    def saved_channel(self):
        mem = self.rtc.memory()         # RTC memory survives deep sleep, not a battery change
        if mem and mem[0] in config.CHANNELS:
            return mem[0]
        try:                            # the file also survives a power cut (POWER_BY_BUTTON variant)
            with open(CHANNEL_FILE) as fh:
                ch = int(fh.read())
        except (OSError, ValueError):
            return None
        return ch if ch in config.CHANNELS else None

    def remember_channel(self, ch):
        self.rtc.memory(bytes([ch]))
        try:                            # written only when the channel changes, so very rarely
            with open(CHANNEL_FILE, "w") as fh:
                fh.write(str(ch))
        except OSError:
            pass

    def set_channel(self, ch):
        try:
            self.sta.config(channel=ch)
            return True
        except (OSError, ValueError):
            return False

    def send(self, payload):
        """Send a packet.  True = the controller acknowledged it (or the blind broadcast went out on every channel)."""
        self.radio_start()
        if self.hub is None:
            sent = False
            for ch in config.CHANNELS:
                if not self.set_channel(ch):
                    continue
                try:
                    self.now.send(BROADCAST, payload, True)
                    sent = True
                except OSError:
                    pass
            return sent
        for ch in channel_order(config.CHANNELS, self.saved_channel()):
            if not self.set_channel(ch):
                continue
            for _ in range(config.TRIES_PER_CHANNEL):
                try:
                    ok = self.now.send(self.hub, payload, True)
                except OSError:
                    ok = False
                if ok:
                    if ch != self.saved_channel():
                        self.remember_channel(ch)
                    return True
        return False

    # ------------------------------------------------------------ button
    def press(self):
        self.led.set(True)
        ok = self.send(make_payload(config.STATION))
        self.led.set(False)
        if ok:
            self.led.blink(1, 120, 60)
        else:
            self.led.blink(3, 60, 80)
        print("press", config.STATION, "ok" if ok else "NO ACK")
        return ok

    def pressed(self):
        return self.button.value() == 0

    def wait_release(self, timeout_ms=30000):
        """Wait until the button has been released steadily for DEBOUNCE_MS."""
        t0 = time.ticks_ms()
        up_since = None
        while time.ticks_diff(time.ticks_ms(), t0) < timeout_ms:
            if self.pressed():
                up_since = None
            elif up_since is None:
                up_since = time.ticks_ms()
            elif time.ticks_diff(time.ticks_ms(), up_since) >= DEBOUNCE_MS:
                return True
            time.sleep_ms(5)
        return False

    def poll(self, duration_ms=None):
        """Handle the button while awake.  duration_ms=None -> forever."""
        t0 = time.ticks_ms()
        last_press = time.ticks_add(t0, -LOCKOUT_MS)
        while duration_ms is None or time.ticks_diff(time.ticks_ms(), t0) < duration_ms:
            if self.pressed():
                time.sleep_ms(DEBOUNCE_MS)
                if self.pressed() and time.ticks_diff(time.ticks_ms(), last_press) >= LOCKOUT_MS:
                    self.press()
                    self.wait_release()
                    last_press = time.ticks_ms()
            time.sleep_ms(10)

    # ------------------------------------------------------------ sleep
    def can_sleep(self):
        return bool(config.DEEP_SLEEP) and esp32 is not None and hasattr(esp32, "wake_on_gpio")

    def sleep(self):
        self.wait_release()
        self.led.set(False)
        esp32.wake_on_gpio((self.button,), esp32.WAKEUP_ALL_LOW)
        machine.deepsleep()

    def idle(self):
        """POWER_BY_BUTTON variant: nothing left to do, wait for the power to go."""
        while True:
            time.sleep_ms(500)

    def run(self):
        if getattr(config, "POWER_BY_BUTTON", False):
            print("remote", config.STATION, "hub", config.HUB_MAC, "power-by-button")
            self.press()                # one press = one packet, even when held for long
            self.idle()
            return
        woke_by_button = machine.reset_cause() == machine.DEEPSLEEP_RESET
        if woke_by_button:
            self.press()
        else:
            # Fresh start (battery, USB, RESET): stay awake for a while so USB can connect.
            print("remote", config.STATION, "hub", config.HUB_MAC, "sleep", self.can_sleep())
            self.led.blink(2, 150, 150)
            if self.can_sleep():
                self.poll(config.AWAKE_AFTER_RESET_S * 1000)
        if self.can_sleep():
            self.sleep()
        if config.DEEP_SLEEP:
            print("No esp32.wake_on_gpio (MicroPython < 1.27?) -- the remote stays awake.")
        self.poll()


if __name__ == "__main__":
    Remote().run()
