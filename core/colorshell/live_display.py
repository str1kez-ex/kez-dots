"""Coalesced output updates for the ColorShell device panel."""

from pathlib import Path
import tempfile
import threading
import time

from gi.repository import GLib
import device_backend as hw


class ColorPreview:
    def __init__(self, screens, name, profiles, report):
        self.screens = screens
        self.name = name
        self.profiles = profiles.copy()
        self.report = report
        self.previous = hw.option("decoration:screen_shader")
        self.paths = [hw.STATE / f"display-{i}.frag" for i in range(2)]
        if self.previous and Path(self.previous) not in self.paths:
            raise ValueError(
                "Сейчас работает другой экранный шейдер. Сначала отключите его."
            )
        self.tmp = tempfile.TemporaryDirectory(dir=GLib.get_user_runtime_dir())
        self.index = 0
        self.timer = 0
        self.guard = None

    def change(self, values):
        self.profiles[self.name] = values
        if not self.timer:
            self.timer = GLib.timeout_add(33, self.render)

    def render(self):
        self.timer = 0
        try:
            if not self.guard:
                self.guard = hw.watchdog(hw.shader_code(self.previous), live=True)
            self.index ^= 1
            path = Path(self.tmp.name) / f"preview-{self.index}.frag"
            path.write_text(hw.shader(self.profiles, self.screens))
            hw.apply(hw.shader_code(path))
        except Exception as e:
            self.report(e)
        return False

    def finish(self, keep=False):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if keep:
            path = ""
            if any(p != hw.COLOR for p in self.profiles.values()):
                path = self.paths[int(self.previous == str(self.paths[0]))]
                hw.save(path.name, hw.shader(self.profiles, hw.monitors()))
                hw.run("glslangValidator", path)
            code = hw.shader_code(path)
            hw.apply(code)
            hw.save("color.json", self.profiles)
            hw.save("color.lua", code)
            self.previous = str(path)
        if self.guard:
            if keep:
                self.guard.stdin.write(b"1")
            self.guard.stdin.close()
            if self.guard.wait(timeout=7) != 0:
                hw.apply(hw.shader_code(self.previous))
            self.guard = None
        self.tmp.cleanup()


class HardwarePreview:
    """One writer per panel. Never queue obsolete intermediate slider values."""

    def __init__(self, name, bus, data, report):
        self.name, self.bus, self.report = name, bus, report
        self.original = {k: v for k, (v, _) in data.items()}
        self.current = self.original.copy()
        self.desired = self.original.copy()
        self.lock = threading.Lock()
        self.running = False
        self.closed = False
        self.done = None
        self.last = 0
        self.connector = next(Path("/sys/class/drm").glob("card*-" + name + "/edid"))
        self.edid = self.connector.read_bytes()

    def change(self, values, done=None):
        with self.lock:
            self.desired = values
            self.done = done
            self.last = time.monotonic()
            if not self.running:
                self.running = True
                threading.Thread(target=self.worker, daemon=False).start()

    def worker(self):
        try:
            while True:
                with self.lock:
                    changes = {
                        k: v for k, v in self.desired.items() if self.current[k] != v
                    }
                    if not changes:
                        self.running = False
                        GLib.idle_add(self.completed, self.last, None)
                        return
                if not self.edid or self.connector.read_bytes() != self.edid:
                    raise ValueError("Подключение монитора изменилось")
                args = [s for k, v in changes.items() for s in (k, str(v))]
                hw.run(
                    "ddcutil",
                    "--bus",
                    self.bus,
                    "--noverify",
                    "--skip-ddc-checks",
                    "setvcp",
                    *args,
                    timeout=8,
                )
                self.current.update(changes)
                time.sleep(0.09)
        except Exception as e:
            with self.lock:
                self.running = False
                GLib.idle_add(self.completed, self.last, e)

    def completed(self, stamp, err):
        if self.closed or stamp != self.last:
            return False
        if err:
            self.report(err)
        elif self.done:
            self.done()
        return False
