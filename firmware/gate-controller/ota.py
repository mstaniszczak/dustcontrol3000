# Dust Control 3000 -- program updates over Wi-Fi for the gate controller (MicroPython; also runs on a PC in tests).
#
# The hub serves the new program files over HTTP and asks for the update over MQTT.  This module:
#   * downloads every file to <name>.new and checks its size and SHA-256 before touching anything,
#   * keeps the running version as <name>.bak and puts the new files in place,
#   * marks the new version "on trial": main.py counts its starts, and app.py confirms it once it reaches the
#     MQTT broker.  A version that crashes, or starts TRIAL_BOOTS times without confirming, is replaced by the
#     previous one automatically -- a bad update never needs the USB cable.
#
# Only APP_FILES are ever updated over Wi-Fi.  main.py (the loader), this file and config.py stay as flashed by USB,
# so the safety net itself cannot be broken by an update.
import json
import os
import socket

try:
    import hashlib
except ImportError:                     # very old MicroPython
    import uhashlib as hashlib
try:
    from binascii import hexlify
except ImportError:
    from ubinascii import hexlify

APP_FILES = ("app.py", "gates.py")      # what an update replaces (in this order for the version hash)
STATE_FILE = "ota.json"
TRIAL_BOOTS = 3                         # starts allowed to a new version before it must have reached the broker
MAX_FILE = 64 * 1024                    # refuse anything bigger: these are small text files
CHUNK = 1024


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def version(files=APP_FILES):
    """Short fingerprint of the program files.  Line endings are ignored, so a copy flashed from Windows (CRLF)
    has the same version as the one the hub serves (LF).  The hub computes it the same way."""
    h = hashlib.sha256()
    for name in files:
        try:
            with open(name, "rb") as fh:
                while True:
                    block = fh.read(CHUNK)
                    if not block:
                        break
                    h.update(block.replace(b"\r", b""))
        except OSError:
            h.update(b"<missing " + name.encode() + b">")
    return hexlify(h.digest()).decode()[:12]


# ---------------------------------------------------------------- trial state
def read_state():
    try:
        with open(STATE_FILE) as fh:
            st = json.load(fh)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(st):
    with open(STATE_FILE, "w") as fh:
        json.dump(st, fh)


def pending():
    return bool(read_state().get("pending"))


def boot_check():
    """Called by main.py at every start.  Returns a note for the hub, or None.
    Counts the starts of a version on trial and goes back to the previous one after TRIAL_BOOTS."""
    st = read_state()
    if st.get("pending"):
        st["boots"] = int(st.get("boots", 0)) + 1
        write_state(st)
        if st["boots"] > TRIAL_BOOTS:
            return rollback("version %s did not reach the hub in %d starts" % (st.get("version"), TRIAL_BOOTS))
        return None
    note = st.get("note")
    if note:                            # report a rollback (or other note) once, then forget it
        st.pop("note", None)
        write_state(st)
    return note


def confirm():
    """The new version works (it reached the broker): keep it.  Returns True if it was on trial."""
    st = read_state()
    if not st.get("pending"):
        return False
    write_state({"pending": False, "version": st.get("version"), "prev": st.get("prev")})
    return True


def rollback(why):
    """Put the previous version (*.bak) back.  Returns the note for the hub."""
    st = read_state()
    restored = []
    for name in APP_FILES:
        bak = name + ".bak"
        if _exists(bak):
            _remove(name)
            os.rename(bak, name)
            restored.append(name)
    note = "update failed (%s), back to version %s" % (why, st.get("prev") or "?")
    if not restored:
        note = "update failed (%s), no previous version to go back to" % why
    write_state({"pending": False, "version": st.get("prev"), "note": note})
    print("OTA:", note)
    return note


# ---------------------------------------------------------------- download and install
def http_get(host, port, path, dest, size, sha256, feed=None, timeout=10):
    """Download http://host:port/path into `dest`.  Returns None when the file is complete and its size and
    SHA-256 match, otherwise an error text (and `dest` is removed)."""
    try:
        addr = socket.getaddrinfo(host, port)[0][-1]
        s = socket.socket()
        try:
            s.settimeout(timeout)
        except (AttributeError, OSError):
            pass
        try:
            s.connect(addr)
            s.send(b"GET " + path.encode() + b" HTTP/1.0\r\nHost: " + host.encode() + b"\r\nConnection: close\r\n\r\n")
            head = b""
            while b"\r\n\r\n" not in head:
                block = s.recv(256)
                if not block:
                    return "%s: connection closed before the headers" % path
                head += block
                if len(head) > 4096:
                    return "%s: headers too long" % path
            head, body = head.split(b"\r\n\r\n", 1)
            status = head.split(b"\r\n", 1)[0].split()
            if len(status) < 2 or status[1] != b"200":
                return "%s: HTTP %s" % (path, status[1].decode() if len(status) > 1 else "?")
            h = hashlib.sha256()
            got = 0
            with open(dest, "wb") as fh:
                while True:
                    if body:
                        got += len(body)
                        if got > size or got > MAX_FILE:
                            raise ValueError("%s: longer than announced" % path)
                        h.update(body)
                        fh.write(body)
                    if feed is not None:
                        feed()
                    body = s.recv(CHUNK)
                    if not body:
                        break
        finally:
            s.close()
    except ValueError as exc:
        _remove(dest)
        return str(exc)
    except OSError as exc:
        _remove(dest)
        return "%s: network error %r" % (path, exc)
    if got != size:
        _remove(dest)
        return "%s: got %d bytes, expected %d" % (path, got, size)
    if hexlify(h.digest()).decode() != sha256:
        _remove(dest)
        return "%s: checksum does not match" % path
    return None


def free_bytes():
    try:
        st = os.statvfs("/")
        return st[0] * st[3]
    except (AttributeError, OSError):
        return None


def check_files(files):
    """Validate the file list from the hub.  Returns [(name, size, sha256)] or an error text."""
    out = []
    try:
        for f in files:
            name, size, sha = str(f["name"]), int(f["size"]), str(f["sha256"]).lower()
            if name not in APP_FILES:
                return "file %s may not be updated" % name
            if not 0 < size <= MAX_FILE or len(sha) != 64:
                return "file %s: bad size or checksum" % name
            out.append((name, size, sha))
    except (KeyError, TypeError, ValueError):
        return "bad file list"
    if not out or len(set(n for n, _, _ in out)) != len(out):
        return "bad file list"
    return out


def install(host, port, files, feed=None, prefix="/fw/"):
    """Download, check and put in place a new program.  Returns None on success (restart to run it), or an
    error text -- then nothing has changed."""
    files = check_files(files)
    if isinstance(files, str):
        return files
    need = sum(size for _, size, _ in files) * 2 + 8192          # .new copies + .bak copies + margin
    free = free_bytes()
    if free is not None and free < need:
        return "not enough flash: %d bytes free, %d needed" % (free, need)
    for name, size, sha in files:
        err = http_get(host, port, prefix + name, name + ".new", size, sha, feed)
        if err:
            for n, _, _ in files:
                _remove(n + ".new")
            return err
    prev = version()
    for name in APP_FILES:              # old backups must not mix with this version on a rollback
        _remove(name + ".bak")
    for name, _, _ in files:            # everything is downloaded and checked: now swap
        if _exists(name):
            os.rename(name, name + ".bak")
        os.rename(name + ".new", name)
    write_state({"pending": True, "boots": 0, "version": version(), "prev": prev})
    return None
