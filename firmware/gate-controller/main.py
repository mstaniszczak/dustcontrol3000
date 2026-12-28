# Dust Control 3000 -- gate controller for the ESP32 (MicroPython >= 1.21): the loader.
#
# Flashed by USB (python firmware/flash.py controller) and never replaced over Wi-Fi, so it is always there to
# catch a bad update.  It starts the program (app.py) and:
#   * a new version that arrived over Wi-Fi is "on trial" (ota.py): the loader counts its starts and runs it
#     under a watchdog; if it crashes, hangs, or does not reach the broker within a few starts, the previous
#     version is put back automatically;
#   * if the program stops with an error, the board restarts after 10 s instead of sitting at the prompt
#     (press Ctrl+C in those 10 s to get the prompt).
import sys
import time

import machine

import ota

note = ota.boot_check()
trial = ota.pending()
watchdog = machine.WDT(timeout=120000) if trial else None
try:
    import app
    app.main(watchdog, note)
except Exception as exc:              # Ctrl+C (KeyboardInterrupt) is not caught: it gives the prompt, e.g. for flashing
    sys.print_exception(exc)
    if trial:
        ota.rollback("the new version stopped with %s" % type(exc).__name__)
        time.sleep(1)
    else:
        print("the program stopped; restarting in 10 s (Ctrl+C for the prompt)")
        time.sleep(10)
    machine.reset()
