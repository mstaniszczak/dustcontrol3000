"""Screen: ILI9341 driver over SPI (Waveshare 2.4" LCD Module) and a dummy display for running without hardware."""
import time


def rgb565_bytes(image):
    """PIL image (RGB) -> big-endian RGB565 bytes, row by row."""
    rgb = image.convert("RGB")
    try:
        import numpy as np
        a = np.asarray(rgb, dtype=np.uint16)
        v = ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)
        return v.astype(">u2").tobytes()
    except ImportError:
        out = bytearray()
        for r, g, b in rgb.getdata():
            v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            out.append(v >> 8)
            out.append(v & 0xFF)
        return bytes(out)


class NullDisplay:
    """No screen.  With `png_path` it saves the latest frame to a file (preview in --sim mode)."""
    width, height = 320, 240

    def __init__(self, png_path=None):
        self.png_path = png_path
        self.lit = True

    def set_backlight(self, on):
        self.lit = bool(on)

    def show(self, image):
        if self.png_path:
            image.save(self.png_path)

    def close(self):
        pass


class ILI9341:
    MADCTL = {0: 0x48, 90: 0x28, 180: 0x88, 270: 0xE8}
    BAND = 8                                    # compare and send in bands of 8 rows

    def __init__(self, dc=25, rst=27, bl=18, spi_bus=0, spi_dev=0, spi_hz=32000000, rotation=90, invert=False, **_):
        import spidev
        from gpiozero import DigitalOutputDevice
        if rotation not in self.MADCTL:
            raise ValueError("rotation must be 0, 90, 180 or 270")
        self.width, self.height = (320, 240) if rotation in (90, 270) else (240, 320)
        self._dc = DigitalOutputDevice(dc)
        self._rst = DigitalOutputDevice(rst, initial_value=True)
        self._bl = DigitalOutputDevice(bl, initial_value=False)
        self._spi = spidev.SpiDev()
        self._spi.open(spi_bus, spi_dev)
        self._spi.max_speed_hz = int(spi_hz)
        self._spi.mode = 0
        self._prev = None
        self._init(rotation, invert)

    def _cmd(self, cmd, data=None):
        self._dc.off()
        self._spi.writebytes([cmd])
        if data:
            self._dc.on()
            self._spi.writebytes2(bytes(data))

    def _init(self, rotation, invert):
        self._rst.off()
        time.sleep(0.02)
        self._rst.on()
        time.sleep(0.15)
        self._cmd(0x01)                         # software reset
        time.sleep(0.15)
        self._cmd(0x11)                         # sleep out
        time.sleep(0.15)
        self._cmd(0x3A, [0x55])                 # 16 bits per pixel
        self._cmd(0x36, [self.MADCTL[rotation]])
        self._cmd(0x21 if invert else 0x20)
        self._cmd(0x29)                         # display on
        time.sleep(0.05)
        self._bl.on()

    def _window(self, y0, y1):
        x1 = self.width - 1
        self._cmd(0x2A, [0, 0, x1 >> 8, x1 & 0xFF])
        self._cmd(0x2B, [y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF])
        self._cmd(0x2C)

    def show(self, image):
        """Sends only the bands that changed (a Pi Zero on SPI does not like full frames)."""
        data = rgb565_bytes(image)
        row = self.width * 2
        band = row * self.BAND
        prev = self._prev
        y = 0
        while y < self.height:
            off = y * row
            if prev is not None and data[off:off + band] == prev[off:off + band]:
                y += self.BAND
                continue
            y0 = y
            while y < self.height and (prev is None or data[y * row:y * row + band] != prev[y * row:y * row + band]):
                y += self.BAND
            y1 = min(y, self.height)
            self._window(y0, y1 - 1)
            self._dc.on()
            self._spi.writebytes2(data[y0 * row:y1 * row])
        self._prev = data

    def set_backlight(self, on):
        """Backlight.  The image keeps being refreshed, so it is up to date the moment the light comes on."""
        if on:
            self._bl.on()
        else:
            self._bl.off()

    def close(self):
        try:
            self._bl.off()
            self._spi.close()
        except Exception:
            pass


def make_display(cfg, sim=False, png_path=None):
    if sim or not cfg.get("enabled", True):
        return NullDisplay(png_path)
    return ILI9341(**{k: v for k, v in cfg.items() if k not in ("enabled", "sleep_s")})
