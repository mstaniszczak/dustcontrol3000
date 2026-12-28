"""The gate controller's program, served to the ESP32 for updates over Wi-Fi.

The files come straight from the repository (firmware/gate-controller), so `install.sh --update` on the Pi also
brings the newest ESP32 program; the hub then offers it to the controller (ALARMS screen, or by itself with
firmware.esp32_update: auto).  The version fingerprint is computed exactly like ota.version() on the ESP32.
"""
import hashlib
import os

APP_FILES = ("app.py", "gates.py")      # the same list as in firmware/gate-controller/ota.py
DEFAULT_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                            "firmware", "gate-controller"))


class Firmware:
    def __init__(self, folder=None):
        self.folder = folder or DEFAULT_DIR
        self._cache = None                # (file stamps, {name: bytes})

    def _stamps(self):
        out = []
        for name in APP_FILES:
            try:
                st = os.stat(os.path.join(self.folder, name))
                out.append((name, st.st_mtime_ns, st.st_size))
            except OSError:
                out.append((name, None, None))
        return tuple(out)

    def files(self):
        """{name: content} with line endings normalised to LF -- what the ESP32 gets.  None if a file is missing."""
        stamps = self._stamps()
        if self._cache is None or self._cache[0] != stamps:
            data = {}
            for name in APP_FILES:
                try:
                    with open(os.path.join(self.folder, name), "rb") as fh:
                        data[name] = fh.read().replace(b"\r", b"")
                except OSError:
                    data = None
                    break
            self._cache = (stamps, data)
        return self._cache[1]

    def version(self):
        data = self.files()
        if data is None:
            return None
        h = hashlib.sha256()
        for name in APP_FILES:
            h.update(data[name])
        return h.hexdigest()[:12]

    def manifest(self, port):
        """The update request for the ESP32 (topic dust/esp32/ota), or None if the files are missing."""
        data = self.files()
        if data is None:
            return None
        return {"port": int(port), "version": self.version(),
                "files": [{"name": n, "size": len(data[n]), "sha256": hashlib.sha256(data[n]).hexdigest()}
                          for n in APP_FILES]}

    def get(self, name):
        """Content of one program file for the web server, or None (unknown name / missing file)."""
        if name not in APP_FILES:
            return None
        data = self.files()
        return None if data is None else data[name]
