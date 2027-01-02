"""320 x 240 screen and the rotary encoder.

Turn  = select a row (header, gates, VACUUM row, footer).  Row height and font size follow the number of
        gates in config.yaml (5 gates: 16 px text, 6 gates: 15 px, 7 gates: 12 px).
Click on the header = STATISTICS screen; there turning changes the time range and a click goes back.
Click on the footer (alarm / OK) = ALARMS screen with the full list; turning scrolls, a click goes back.
Click = AUTO: on a bench row, starts/stops that bench's extraction (like its button / remote);
              on the VACUUM row, stops the bench extraction.
        MANUAL: opens/closes the selected gate or toggles the vacuum.
Hold  = AUTO <-> MANUAL.  In MANUAL, holding on a gate row opens the CALIBRATE screen for that gate
        (to return to AUTO, hold on the header, the VACUUM row or the footer).
        On the ALARMS screen, when the hub has a newer program for the ESP32: hold = update it over Wi-Fi.

CALIBRATE screen: turning selects a menu item, a click runs it, holding exits.
  MOVE          click = move mode: turning moves the servo by STEP, a click ends it
  STEP          click changes the step: 10 -> 2 -> 50 us
  SAVE AS OPEN / SAVE AS CLOSED   store the current pulse in the ESP32
  TEST OPEN / TEST CLOSED         drive to the stored position
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 320, 240
BG, FG, DIM = (12, 14, 18), (235, 235, 235), (120, 126, 134)
GREEN, RED, AMBER, BLUE = (60, 200, 110), (235, 80, 70), (245, 180, 40), (70, 150, 240)
HEAD_H, FOOT_Y = 26, 201
COL2 = 150                           # second column: gate state / energy

_FONT_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf")


def _font(size):
    for path in _FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


CAL_ITEMS = ("MOVE", "STEP", "SAVE AS OPEN", "SAVE AS CLOSED", "TEST OPEN", "TEST CLOSED", "BACK")
CAL_STEPS = (10, 2, 50)
CAL_MIN_US, CAL_MAX_US = 500, 2500

UPDATE_TEXT = {"available": "ESP32 UPDATE: SEE ALARMS", "busy": "ESP32 UPDATING...",
               "usb": "ESP32: USB FLASH ONCE FOR UPDATES"}

GATE_TEXT = {"OPEN": ("OPEN", GREEN), "CLOSED": ("CLOSED", DIM), "MOVING": ("MOVING", AMBER),
             "UNKNOWN": ("NO CAL.", RED), "?": ("?", RED)}


class Screen:
    def __init__(self):
        self.f_head, self.f_small = _font(15), _font(12)
        self._row_fonts = {}
        self.n = 6                        # number of gates; set on every render
        self.cursor = 0                   # -1 = header (statistics), 0..n-1 gates, n = vacuum
        self.page = "main"                # "main", "stats", "alarms" or "cal"
        self.alarm_top = 0                # first visible alarm on the ALARMS screen
        self.f_big = _font(22)
        self.outbox = []                  # (topic, payload) to send over MQTT -- calibration commands
        self.actions = []                 # requests for the app, e.g. "esp_update"
        self.esp_update = None            # last seen update state (None / available / busy / usb)
        self.cal_gate = self.cal_label = None
        self.cal_sel, self.cal_adjust, self.cal_us, self.cal_step_i, self.cal_moved = 0, False, 1500, 0, False
        self.cal_msg = ""
        self.range_i = 0                  # selected range on the statistics screen
        self.stats_enabled = True
        self.f_row = self._row_font(16)   # statistics screen

    def _row_font(self, size):
        if size not in self._row_fonts:
            self._row_fonts[size] = _font(size)
        return self._row_fonts[size]

    def move(self, delta):
        if self.page == "stats":
            self.range_i += delta
        elif self.page == "alarms":
            self.alarm_top = max(0, self.alarm_top + delta)       # upper limit: render_alarms
        elif self.page == "cal":
            if self.cal_adjust:
                us = max(CAL_MIN_US, min(CAL_MAX_US, self.cal_us + delta * CAL_STEPS[self.cal_step_i]))
                if us != self.cal_us or not self.cal_moved:
                    self.cal_us, self.cal_moved, self.cal_msg = us, True, ""
                    self.outbox.append(("dust/cal/%s" % self.cal_gate, str(us)))
            else:
                self.cal_sel = (self.cal_sel + delta) % len(CAL_ITEMS)
        else:                             # -1 header, 0..n-1 gates, n vacuum, n+1 footer (alarms)
            self.cursor = (self.cursor + 1 + delta) % (self.n + 3) - 1

    def nav(self, delta):
        """Up (-1) / down (+1) buttons: like turning the knob, except that UP raises the pulse when calibrating."""
        self.move(-delta if self.page == "cal" and self.cal_adjust else delta)

    def render(self, snap, mqtt_ok=True):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        rows = snap["rows"]
        self.n = len(rows)
        self.cursor = min(self.cursor, self.n + 1)
        row_h = min(29, (FOOT_Y - HEAD_H) // (self.n + 1))        # gate rows + the VACUUM row
        size = max(11, min(16, int(row_h * 0.6)))                 # 5 gates: 16 px, 6 gates: 15 px, 7 gates: 12 px
        f_row, ty = self._row_font(size), (row_h - size) // 2 - 1
        manual = snap["mode"] == "MANUAL"
        d.rectangle([0, 0, W, HEAD_H - 1], fill=(BLUE if not manual else AMBER))
        d.text((6, 4), "> STATISTICS" if self.cursor == -1 else "DUST CONTROL 3000", font=self.f_head, fill=(0, 0, 0))
        mode_txt = snap["mode"]
        d.text((W - 6 - d.textlength(mode_txt, font=self.f_head), 4), mode_txt, font=self.f_head, fill=(0, 0, 0))

        def right(y, txt, col, font=None):
            font = font or f_row
            d.text((W - 6 - d.textlength(txt, font=font), y), txt, font=font, fill=col)

        for i, row in enumerate(rows):
            y = HEAD_H + i * row_h
            if i == self.cursor:
                d.rectangle([0, y, W, y + row_h - 1], fill=(32, 38, 48))
                d.text((4, y + ty), ">", font=f_row, fill=FG)
            d.text((20, y + ty), row["label"], font=f_row, fill=FG if row["want_open"] else DIM)
            txt, col = GATE_TEXT.get(row["state"], (row["state"], RED))
            if row["state"] == "UNKNOWN" and row.get("calibrated"):
                txt, col = "READY", DIM          # calibrated, just not moved since boot / calibration
            d.text((COL2, y + ty), txt, font=f_row, fill=col)
            if row["machine"] is not None:
                if row["machine"] == "RUNNING":
                    wtxt, wcol = "%d W" % round(row["watts"] or 0), GREEN
                elif row["machine"] == "IDLE":
                    wtxt, wcol = "%d W" % round(row["watts"] or 0), DIM
                elif row["machine"] == "NO THRESHOLDS":
                    wtxt, wcol = ("%d W" % round(row["watts"])) if row["watts"] is not None else "--", AMBER
                else:
                    wtxt, wcol = "?", RED
                right(y + ty, wtxt, wcol)
            elif row.get("active"):                               # bench with extraction on
                right(y + ty, "ACTIVE", AMBER)

        y = HEAD_H + self.n * row_h
        if self.cursor == self.n:
            d.rectangle([0, y, W, y + row_h - 1], fill=(32, 38, 48))
            d.text((4, y + ty), ">", font=f_row, fill=FG)
        d.text((20, y + ty), "VACUUM", font=f_row, fill=FG)
        vtxt, vcol = ("ON", GREEN) if snap["vacuum"] else ("OFF", DIM)
        d.text((COL2, y + ty), vtxt, font=f_row, fill=vcol)
        if snap["cleaning"]:
            right(y + (row_h - 12) // 2 - 1, snap.get("station") or "MANUAL", AMBER, self.f_small)

        d.line([0, FOOT_Y, W, FOOT_Y], fill=(50, 56, 66))
        line = snap["notice"] or (snap["alarms"][0] if snap["alarms"] else "OK")
        more = len(snap["alarms"]) - (0 if snap["notice"] else 1)
        col = AMBER if snap["notice"] else (RED if snap["alarms"] else GREEN)
        upd = snap.get("esp_update")
        if line == "OK" and upd in UPDATE_TEXT:                   # nothing more urgent: say the ESP32 can be updated
            line, col = UPDATE_TEXT[upd], BLUE
        fx = 6
        if self.cursor == self.n + 1:                             # footer selected: a click shows all alarms
            d.rectangle([0, FOOT_Y + 1, W, FOOT_Y + 19], fill=(32, 38, 48))
            d.text((4, FOOT_Y + 4), ">", font=self.f_small, fill=FG)
            fx = 16
        d.text((fx, FOOT_Y + 4), line[:36], font=self.f_small, fill=col)
        status = "ESP %s  MQTT %s" % ("OK" if snap["esp_online"] else "--", "OK" if mqtt_ok else "--")
        if more > 0:
            status = "+%d more  " % more + status
        d.text((6, FOOT_Y + 20), status, font=self.f_small, fill=DIM)
        return img

    # ------------------------------------------------------------ gate calibration
    def take_outbox(self):
        out, self.outbox = self.outbox, []
        return out

    def take_actions(self):
        out, self.actions = self.actions, []
        return out

    def cal_key(self):
        return (self.cal_gate, self.cal_sel, self.cal_adjust, self.cal_us, self.cal_step_i, self.cal_moved, self.cal_msg)

    def cal_enter(self, controller, gate):
        """Open the CALIBRATE screen.  Nothing moves yet: the servo gets a pulse only in MOVE mode."""
        self.page, self.cal_gate, self.cal_label = "cal", gate.name, gate.label
        self.cal_sel, self.cal_adjust, self.cal_moved, self.cal_msg = 0, False, False, ""
        saved = controller.gate_cal.get(gate.name) or [None, None]
        state = controller.gate_state.get(gate.name)
        start = saved[0] if state == "OPEN" else saved[1] if state == "CLOSED" else None
        self.cal_us = int(start) if start is not None else 1500    # start where the gate is, if that is known

    def cal_click(self):
        item = CAL_ITEMS[self.cal_sel]
        t = "dust/cal/%s" % self.cal_gate
        if self.cal_adjust:
            self.cal_adjust = False
        elif item == "MOVE":
            self.cal_adjust, self.cal_msg = True, ""
        elif item == "STEP":
            self.cal_step_i = (self.cal_step_i + 1) % len(CAL_STEPS)
        elif item in ("SAVE AS OPEN", "SAVE AS CLOSED"):
            if not self.cal_moved:                # the ESP32 stores ITS last pulse; without a move it could differ from the screen
                self.cal_msg = "MOVE THE SERVO FIRST"
                return
            end = "open" if item.endswith("OPEN") else "closed"
            self.outbox.append((t + "/save", end))
            self.cal_msg = "SAVED %s = %d" % (end.upper(), self.cal_us)
        elif item in ("TEST OPEN", "TEST CLOSED"):
            self.outbox.append((t + "/test", "open" if item.endswith("OPEN") else "closed"))
            self.cal_moved, self.cal_msg = False, ""      # the servo left the position shown on screen
        else:
            self.page = "main"

    def render_cal(self, snap):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        row = next((r for r in snap["rows"] if r["gate"] == self.cal_gate), None) or {}
        d.rectangle([0, 0, W, HEAD_H - 1], fill=AMBER)
        d.text((6, 4), "CALIBRATE", font=self.f_head, fill=(0, 0, 0))
        lab = str(self.cal_label)
        d.text((W - 6 - d.textlength(lab, font=self.f_head), 4), lab, font=self.f_head, fill=(0, 0, 0))
        d.text((8, HEAD_H + 3), "%d us" % self.cal_us, font=self.f_big, fill=AMBER if self.cal_adjust else FG)
        if not snap.get("esp_online", True):
            stxt, scol = "ESP32 OFFLINE", RED
        else:
            stxt, scol = GATE_TEXT.get(row.get("state"), (str(row.get("state", "?")), RED))
            if row.get("state") == "UNKNOWN":
                stxt, scol = ("MOVED", AMBER) if self.cal_moved else ("READY", DIM) if row.get("calibrated") else ("NO CAL.", RED)
        d.text((W - 6 - d.textlength(stxt, font=self.f_row), HEAD_H + 7), stxt, font=self.f_row, fill=scol)
        saved = row.get("cal") or [None, None]
        fmt = lambda v: "--" if v is None else str(int(v))
        line = "saved  open: %s   closed: %s" % (fmt(saved[0]), fmt(saved[1]))
        d.text((8, HEAD_H + 32), line, font=self.f_small, fill=DIM)
        y0, rh = HEAD_H + 50, 19
        for i, item in enumerate(CAL_ITEMS):
            y = y0 + i * rh
            sel = i == self.cal_sel
            if sel:
                d.rectangle([0, y, W, y + rh - 1], fill=(120, 84, 10) if self.cal_adjust else (32, 38, 48))
                d.text((4, y + 2), ">", font=self.f_small, fill=FG)
            text = item
            if item == "MOVE" and self.cal_adjust:
                text = "MOVE   < turn the knob >"
            elif item == "STEP":
                text = "STEP   %d us" % CAL_STEPS[self.cal_step_i]
            d.text((20, y + 2), text, font=self.f_small, fill=FG if sel else DIM)
        hint = "turn: move servo    click: done" if self.cal_adjust else "turn: select   click: OK   hold: exit"
        if self.cal_msg and not self.cal_adjust:                  # confirmation or refusal instead of the hint
            d.text((8, H - 17), self.cal_msg, font=self.f_small, fill=RED if "FIRST" in self.cal_msg else GREEN)
        else:
            d.text((8, H - 17), hint, font=self.f_small, fill=DIM)
        return img

    ALARM_ROWS = 9

    def render_alarms(self, snap):
        """Full alarm list (the main screen footer shows only one)."""
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        alarms = list(snap["alarms"])
        self.esp_update = upd = snap.get("esp_update")
        d.rectangle([0, 0, W, HEAD_H - 1], fill=RED if alarms else GREEN)
        d.text((6, 4), "ALARMS", font=self.f_head, fill=(0, 0, 0))
        cnt = str(len(alarms))
        d.text((W - 6 - d.textlength(cnt, font=self.f_head), 4), cnt, font=self.f_head, fill=(0, 0, 0))
        rows = self.ALARM_ROWS - (2 if upd in UPDATE_TEXT else 0)
        self.alarm_top = max(0, min(self.alarm_top, len(alarms) - rows))
        y = HEAD_H + 6
        if upd in UPDATE_TEXT:                                    # ESP32 program update: two lines on top
            d.text((8, y), {"available": "ESP32: NEW PROGRAM ON THE HUB", "busy": "ESP32: UPDATING...",
                            "usb": "ESP32: OLD PROGRAM, NO WI-FI UPDATES"}[upd], font=self.f_small, fill=BLUE)
            d.text((8, y + 18), {"available": "hold the knob to install it over Wi-Fi",
                                 "busy": "the gates restart in a moment",
                                 "usb": "flash it by USB once (docs: section 9)"}[upd], font=self.f_small, fill=DIM)
            y += 40
        if not alarms:
            d.text((8, y), "NO ALARMS", font=self.f_row, fill=GREEN)
        for i, text in enumerate(alarms[self.alarm_top:self.alarm_top + rows], self.alarm_top + 1):
            d.text((8, y), "%d." % i, font=self.f_small, fill=DIM)
            d.text((34, y), text[:38], font=self.f_small, fill=FG)
            y += 20
        foot = "click: back    hold: update ESP32" if upd == "available" else "click: back"
        if len(alarms) > rows:
            foot = "turn: scroll (%d-%d of %d)    click: back" % (
                self.alarm_top + 1, min(len(alarms), self.alarm_top + rows), len(alarms))
        d.text((8, H - 20), foot, font=self.f_small, fill=DIM)
        return img

    def render_stats(self, view):
        from .stats import fmt_energy, fmt_time
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, HEAD_H - 1], fill=GREEN)
        d.text((6, 4), "STATISTICS", font=self.f_head, fill=(0, 0, 0))
        rtxt = "< %s >" % view["range"]
        d.text((W - 6 - d.textlength(rtxt, font=self.f_head), 4), rtxt, font=self.f_head, fill=(0, 0, 0))
        d.text((COL2, HEAD_H + 4), "ENERGY", font=self.f_small, fill=DIM)
        d.text((W - 6 - d.textlength("RUN h:mm", font=self.f_small), HEAD_H + 4), "RUN h:mm", font=self.f_small, fill=DIM)
        y = HEAD_H + 22
        for row in view["rows"]:
            d.text((8, y), row["label"], font=self.f_row, fill=FG)
            d.text((COL2, y), fmt_energy(row["wh"]), font=self.f_row, fill=GREEN if row["wh"] > 0 else DIM)
            t = fmt_time(row["run_s"])
            d.text((W - 6 - d.textlength(t, font=self.f_row), y), t, font=self.f_row, fill=FG if row["run_s"] > 0 else DIM)
            y += 28
        d.line([0, y + 2, W, y + 2], fill=(50, 56, 66))
        y += 8
        d.text((8, y), "TOTAL", font=self.f_row, fill=AMBER)
        d.text((COL2, y), fmt_energy(view["total_wh"]), font=self.f_row, fill=AMBER)
        t = fmt_time(view["total_run_s"])
        d.text((W - 6 - d.textlength(t, font=self.f_row), y), t, font=self.f_row, fill=AMBER)
        foot = "turn: range    click: back"
        if view.get("cost") is not None:
            foot = ("cost: %.2f %s" % (view["cost"], view.get("currency", ""))).rstrip() + "    click: back"
        d.text((8, H - 20), foot, font=self.f_small, fill=DIM)
        return img

    def click(self, controller, now):
        """Short press of the encoder."""
        if self.page == "cal":
            self.cal_click()
        elif self.page in ("stats", "alarms"):
            self.page = "main"
        elif self.cursor == len(controller.cfg.gates) + 1:
            self.page, self.alarm_top = "alarms", 0
        elif self.cursor == -1:
            if self.stats_enabled:
                self.page = "stats"
            else:
                controller._say("STATISTICS DISABLED", now)
        elif self.cursor >= len(controller.cfg.gates):
            controller.toggle_cleaning(now)
        elif controller.mode == "MANUAL":
            controller.manual_toggle(controller.cfg.gates[self.cursor].name, now)
        else:
            gate = controller.cfg.gates[self.cursor].name
            for st in controller.cfg.stations.values():
                if st.gate == gate:
                    controller.on_button(st.name, now)
                    return
            controller._say("HOLD = MANUAL MODE", now)

    def hold(self, controller, now):
        if self.page == "alarms" and self.esp_update == "available":
            self.actions.append("esp_update")             # stay on the ALARMS screen to watch it
            return
        if self.page in ("stats", "alarms", "cal"):
            self.page, self.cal_adjust = "main", False
            return
        if controller.mode == "MANUAL" and 0 <= self.cursor < len(controller.cfg.gates):
            self.cal_enter(controller, controller.cfg.gates[self.cursor])
            return
        if controller.mode == "AUTO":
            controller.set_mode("MANUAL", now)
            controller._say("HOLD ON A GATE = CALIBRATE", now)
        else:
            controller.set_mode("AUTO", now)


class KeyFilter:
    """Filters contact bounce and noise on the button wire.

    A press counts when the contact was closed for at least `min_press_s` and at least `lockout_s` has passed
    since the previous accepted release.  Without this one click can give 2-3 events (a gate in MANUAL
    toggles twice), and a spike from the neighbouring encoder wire looks like a click.
    """

    def __init__(self, min_press_s=0.025, lockout_s=0.15):
        self.min_press_s, self.lockout_s = min_press_s, lockout_s
        self._t_press = None
        self._t_last = -1e9
        self._ignore = False

    def press(self, t):
        self._ignore = (t - self._t_last) < self.lockout_s
        self._t_press = t

    def release(self, t):
        """Returns (accepted?, press duration in s, reason for rejecting or None)."""
        if self._t_press is None:
            return False, 0.0, "release without press"
        dur, self._t_press = t - self._t_press, None
        if self._ignore:
            return False, dur, "bounce (%.0f ms after the last one)" % ((t - dur - self._t_last) * 1000)
        if dur < self.min_press_s:
            return False, dur, "too short"
        self._t_last = t
        return True, dur, None


def turned_during(press_t, release_t, rotations, guard_s):
    """Was the knob turned during the press, or just before / after it?  A real click does not coincide with
    turning; when the KEY wire picks up S1 / S2 (or the knob flexes while turning) a "click" comes with it."""
    return any(press_t - guard_s <= t <= release_t + guard_s for t in rotations)


class Buttons:
    """Up / down / enter buttons (hub HAT connector BUTTONS).  Events: ('nav', -1/+1), ('click',), ('hold',).
    Holding up or down repeats; enter works like the knob's push button (click, hold = the same actions)."""

    def __init__(self, cfg, enc_cfg, queue):
        import logging
        import time
        from gpiozero import Button
        self._log, self._now, self._queue = logging.getLogger("dust.ui"), time.monotonic, queue
        rep = float(cfg.get("repeat_s", 0.15))
        self._nav = []
        for key, step in (("up", -1), ("down", 1)):
            b = Button(int(cfg[key]), pull_up=True, bounce_time=0.02, hold_time=0.5, hold_repeat=True)
            b.when_pressed = lambda s=step, b=b: self._step(s, b)
            b.when_held = lambda s=step, b=b: self._repeat(s, b, rep)
            self._nav.append(b)
        self._enter = Button(int(cfg["enter"]), pull_up=True, bounce_time=0.01,
                             hold_time=float(enc_cfg.get("hold_s", 1.5)))
        self._filter = KeyFilter(float(enc_cfg.get("min_press_s", 0.025)), float(enc_cfg.get("lockout_s", 0.15)))
        self._held = False
        self._enter.when_pressed = lambda: self._filter.press(self._now())
        self._enter.when_held = self._on_held
        self._enter.when_released = self._on_released

    def _step(self, step, button):
        button.hold_time = 0.5                        # a new press: the first repeat comes after 0.5 s again
        self._queue.put(("nav", step))

    def _repeat(self, step, button, period):
        button.hold_time = period                     # first repeat after 0.5 s, then every `period`
        self._queue.put(("nav", step))

    def _on_held(self):
        self._held = True
        self._log.info("enter: hold")
        self._queue.put(("hold",))

    def _on_released(self):
        ok, dur, why = self._filter.release(self._now())
        if self._held:
            self._held = False
            return
        if ok:
            self._log.info("enter: click (pressed %.0f ms)", dur * 1000)
            self._queue.put(("click",))
        else:
            self._log.info("enter: ignored, %s (pressed %.0f ms)", why, dur * 1000)


class Encoder:
    """Encoder on gpiozero.  Events go to the queue as ('rotate', +1/-1), ('click',), ('hold',)."""

    def __init__(self, cfg, queue):
        import logging
        import time
        from gpiozero import Button, RotaryEncoder
        self._log, self._now = logging.getLogger("dust.ui"), time.monotonic
        a, b = (cfg["b"], cfg["a"]) if cfg.get("reverse") else (cfg["a"], cfg["b"])
        self._enc = RotaryEncoder(a, b, max_steps=0)
        self._key = Button(cfg["key"], pull_up=True, bounce_time=0.01, hold_time=float(cfg.get("hold_s", 1.5)))
        self._filter = KeyFilter(float(cfg.get("min_press_s", 0.025)), float(cfg.get("lockout_s", 0.15)))
        self._held = False
        self._guard = float(cfg.get("rotate_guard_s", 0.15))
        self._rot = []                    # times of the latest rotations
        self._enc.when_rotated_clockwise = lambda: self._on_rotate(1)
        self._enc.when_rotated_counter_clockwise = lambda: self._on_rotate(-1)
        self._key.when_pressed = lambda: self._filter.press(self._now())
        self._key.when_held = self._on_held
        self._key.when_released = self._on_released
        self._queue = queue

    def _on_rotate(self, step):
        self._rot = (self._rot + [self._now()])[-8:]
        self._queue.put(("rotate", step))

    def _on_held(self):
        if turned_during(self._now() - self._key.hold_time, self._now(), self._rot, self._guard):
            self._log.info("key: hold ignored, the knob was being turned")
            self._held = True             # the release must not produce a click
            return
        self._held = True
        self._log.info("key: hold")
        self._queue.put(("hold",))

    def _confirm_click(self, t_press, t_release, dur):
        """Called guard_s after the release: the click counts only if there was no rotation meanwhile."""
        if turned_during(t_press, t_release, self._rot, self._guard):
            self._log.info("key: ignored, the knob was being turned (pressed %.0f ms)", dur * 1000)
        else:
            self._log.info("key: click (pressed %.0f ms)", dur * 1000)
            self._queue.put(("click",))

    def _on_released(self):
        ok, dur, why = self._filter.release(self._now())
        if self._held:
            self._held = False
            return
        if ok:
            import threading
            t = self._now()
            threading.Timer(self._guard, self._confirm_click, (t - dur, t, dur)).start()
        else:
            self._log.info("key: ignored, %s (pressed %.0f ms)", why, dur * 1000)
