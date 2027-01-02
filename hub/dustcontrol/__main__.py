"""Run:  python3 -m dustcontrol --config config.yaml  [--sim] [--png frame.png]"""
import argparse
import logging
import sys

from . import __version__, config
from .app import App, PahoBus
from .display import make_display
from .ui import Encoder, Screen


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dustcontrol", description="Dust Control 3000 %s" % __version__)
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--sim", action="store_true", help="run without the screen and encoder (e.g. on a PC)")
    ap.add_argument("--png", default=None, help="with --sim, save the latest screen frame to this PNG file")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        cfg = config.load(args.config)
    except (OSError, config.ConfigError) as exc:
        print("Configuration error: %s" % exc, file=sys.stderr)
        return 2
    display = make_display(cfg.display, sim=args.sim, png_path=args.png)
    bus = PahoBus(cfg.mqtt)
    stats = None
    screen = Screen()
    if cfg.stats.get("enabled", True):
        from .stats import Stats
        stats = Stats(cfg.stats["db_path"], list(cfg.machines), flush_s=float(cfg.stats.get("flush_s", 300)))
    else:
        screen.stats_enabled = False
    web_port = cfg.web["port"]
    firmware, fw_port = None, 0
    if cfg.firmware["esp32_update"] != "off":   # the ESP32 program files, for updates over Wi-Fi
        from .firmware import Firmware
        firmware = Firmware(cfg.firmware.get("dir"))
        fw_port = int(cfg.firmware.get("port") or web_port or 8080)
    app = App(cfg, bus, display=display, screen=screen, stats=stats, firmware=firmware, fw_port=fw_port)
    from . import web
    for port, page, files, phone in ((web_port, stats, firmware if fw_port == web_port else None, app),
                                     (fw_port if fw_port != web_port else 0, None, firmware, None)):
        if not port:
            continue
        try:
            web.start(page, cfg, port, files, phone)
            if phone is not None:
                logging.info("web page: http://<pi address>:%d (%s)", port,
                             "PIN set: can control" if cfg.web["pin"] else "no web.pin: view only")
            if files is not None:
                logging.info("ESP32 program files for updates: http://<pi address>:%d/fw/ (version %s)",
                             port, files.version())
        except OSError as exc:
            logging.warning("web server on port %d did not start: %s", port, exc)
            if files is not None:
                app.firmware = firmware = None      # no server, no updates
    bus.attach(app)
    encoder = None
    if not args.sim and cfg.encoder.get("enabled", True):
        encoder = Encoder(cfg.encoder, app.events)      # keep a reference so the GPIO callbacks stay alive
    buttons = None
    if not args.sim and cfg.buttons.get("enabled"):
        from .ui import Buttons
        buttons = Buttons(cfg.buttons, cfg.encoder, app.events)   # keep a reference so the callbacks stay alive
    hub_button = None
    if not args.sim and cfg.hub_button.get("enabled"):
        from gpiozero import Button
        import time
        from .ui import KeyFilter
        hub_button = Button(int(cfg.hub_button["pin"]), pull_up=True, bounce_time=0.01)
        hub_filter = KeyFilter(float(cfg.hub_button.get("min_press_s", 0.03)), float(cfg.hub_button.get("lockout_s", 0.3)))
        def _hub_released():
            ok, dur, why = hub_filter.release(time.monotonic())
            if ok:
                app.events.put(("button", cfg.hub_button["station"]))
            else:
                logging.getLogger("dust.ui").info("hub button: ignored, %s (pressed %.0f ms)", why, dur * 1000)
        hub_button.when_pressed = lambda: hub_filter.press(time.monotonic())
        hub_button.when_released = _hub_released
    bus.start()
    try:
        app.run()
    except KeyboardInterrupt:
        pass
    finally:
        display.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
