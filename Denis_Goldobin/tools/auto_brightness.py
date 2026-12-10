"""Monitor brightness that follows the desk display's light sensor, and learns
what you like.

Run:  python auto_brightness.py [COM18]
      python auto_brightness.py --mouse    (test: read the mouse battery once)
Normally tools/DeskLink.exe runs it (source and build line in tools/desklink/):
pythonw in the background under the DeskLink name and icon, started with
Windows once you say yes on its first double-click. Without a console the
output goes to logs/desklink.log. Only one copy runs at a time; it keeps
retrying while the board is unplugged or being flashed.

At start and every 12 h it backs up the board's data logs (daily readings,
events.csv, play_sessions.csv) from its SD card to logs/board/ next to this
file (see backup_logs and logs/README.md).

It also sends the board game stats from RivaTuner Statistics Server (FPS,
1% / 0.1% lows, session time) and the wireless mouse's battery level; see
the Rtss and Mouse classes. Needs: pip install pyserial monitorcontrol hidapi

How it learns: whenever you change the monitor's brightness yourself (its
buttons, or any app), the script notices on its next check and remembers
"at this many lux I want this brightness". The curve is drawn through those
points on a log-lux scale, so a handful of adjustments over a day or two
(dark, lamp, cloudy, sunny) is enough. Points live in brightness_points.json
next to this file; delete it to start over.

Rules (from CLAUDE.md): change only when the target differs by more than 5
points, and at most once a minute. Lux is the median of the last minute, so
a hand or shadow passing the sensor doesn't count.
Note: while this runs, nothing else (Arduino tools, my scripts) can use the port.
"""
import json, math, re, statistics, sys, time
from pathlib import Path
import serial
from monitorcontrol import get_monitors

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
WIN = sys.platform == "win32"


def default_port():
    """COM18 on Windows; on Linux the board's /dev/serial/by-id link (stable name), else /dev/ttyACM0."""
    if WIN:
        return "COM18"
    ids = sorted(Path("/dev/serial/by-id").glob("*Espressif*")) or sorted(Path("/dev/serial/by-id").glob("*"))
    return str(ids[0]) if ids else "/dev/ttyACM0"


PORT = ARGS[0] if ARGS else default_port()
POINTS = Path(__file__).with_name("brightness_points.json")
DEFAULT = [[0, 0], [2, 5], [20, 35], [200, 70], [1000, 100]]  # starting guess: [lux, %]
CHECK_S, MIN_STEP, MIN_GAP_S = 5, 5, 15
LOCK_TEST_S = 900  # while the monitor ignores brightness (HDR), probe this rarely
BACKUP, BACKUP_S = Path(__file__).with_name("logs") / "board", 12 * 3600
LOG = Path(__file__).with_name("logs") / "desklink.log"


def load():
    return json.loads(POINTS.read_text()) if POINTS.exists() else DEFAULT


def save(points):
    POINTS.write_text(json.dumps(sorted(points)))


def fit(points):
    """A straight line in log10(1+lux) through the learned points, clamped to
    0..100 % (perceived brightness is roughly logarithmic in light). Points at
    0 % or 100 % only say "at least / at most this dark / bright": they join the
    fit only where the line disagrees with them. Returns (slope, intercept) or
    None with fewer than 2 points in between 0 and 100 %."""
    pts = [(math.log10(1 + l), v) for l, v in points]
    use = [p for p in pts if 0 < p[1] < 100]
    if len(use) < 2 or max(x for x, _ in use) - min(x for x, _ in use) < 0.3:
        return None
    for _ in range(5):
        n = len(use)
        mx, my = sum(x for x, _ in use) / n, sum(v for _, v in use) / n
        sxx = sum((x - mx) ** 2 for x, _ in use)
        a = sum((x - mx) * (v - my) for x, v in use) / sxx
        b = my - a * mx
        bad = [p for p in pts if (p[1] <= 0 and a * p[0] + b > 0) or (p[1] >= 100 and a * p[0] + b < 100)]
        new = sorted(set(use) | set(bad))
        if new == sorted(use):
            break
        use = new
    return (a, b) if a > 0 else None


def describe(points):
    """'0 % up to 14 lux, 100 % from 1080 lux' for the log."""
    f = fit(points)
    if not f:
        return "piecewise through the learned points (too few to fit a line)"
    a, b = f
    return f"0 % up to {10 ** (-b / a) - 1:.0f} lux, 100 % from {10 ** ((100 - b) / a) - 1:.0f} lux, {a:.0f} % per decade of lux"


def curve(points, lux):
    """Brightness for this lux: the fitted line (see fit), or piecewise-linear in
    log10(1+lux) through the points while there are too few to fit."""
    f = fit(points)
    if f:
        return min(100.0, max(0.0, f[0] * math.log10(1 + lux) + f[1]))
    pts = sorted(points)
    x = math.log10(1 + lux)
    xs = [math.log10(1 + p[0]) for p in pts]
    if x <= xs[0]:
        return pts[0][1]
    for (x0, (_, y0)), (x1, (_, y1)) in zip(zip(xs, pts), zip(xs[1:], pts[1:])):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return pts[-1][1]


def learn(points, lux, value):
    """Replace points near this lux (within ~0.15 decades) with the new one."""
    x = math.log10(1 + lux)
    kept = [p for p in points if abs(math.log10(1 + p[0]) - x) > 0.15]
    kept.append([round(lux, 1), value])
    save(kept)
    print(f"learned: {lux:.0f} lux -> {value} %; curve now {describe(kept)}")
    return kept


def ddc(mon, fn, *args):
    """DDC/CI over the monitor cable fails now and then; retry a few times."""
    for attempt in range(3):
        try:
            with mon as m:
                return getattr(m, fn)(*args)
        except Exception:
            time.sleep(0.5)
    return None


class Rtss:
    """Game FPS, 1% / 0.1% lows and session time from RivaTuner Statistics
    Server's shared memory. poll() runs on its own thread (about 20 times a
    second) so no frame times are missed; stats() is called once a second.

    FPS is RTSS's own once-a-second figure. The lows come from every frame's
    time (RTSS keeps the last 1024 in a ring buffer per app, shared memory
    v2.5+): the 99th / 99.9th percentile frame time of the last LOWS_S
    seconds, as FPS. Older RTSS: no lows, "--" on the board.
    A session is one game process; it survives the game being gone for up to
    SESSION_GAP_S (alt-tab to the desktop, a long loading screen)."""
    LOWS_S, SESSION_GAP_S = 120, 300
    # RTSS_SHARED_MEMORY_APP_ENTRY offsets (RTSSSharedMemory.h)
    TIME0, FRAMETIME, FT_BUF, FT_POS, FT_LEN, ENTRY_V25 = 268, 280, 924, 5020, 1024, 5028

    def __init__(self):
        import collections, threading
        self.lock = threading.Lock()
        self.fps, self.pid = -1.0, 0
        self.frames = collections.deque()  # (time, frame time in us)
        self.ring_pos, self.ring_moved = None, 0.0
        self.sessions = {}  # pid -> [start, last seen]; a pid can come back (alt-tab between two games)

    def run(self):
        if not WIN:  # RTSS is Windows only: no FPS on Linux, the board shows "--"
            return
        while True:
            try:
                self.poll()
            except Exception as e:  # never let a bad read kill the thread
                print(f"RTSS read failed: {e}")
                time.sleep(1)
            time.sleep(0.05)

    def poll(self):
        import ctypes, ctypes.wintypes as wt, struct
        k32 = ctypes.windll.kernel32
        k32.OpenFileMappingW.restype = wt.HANDLE
        k32.MapViewOfFile.restype = ctypes.c_void_p
        h = k32.OpenFileMappingW(0x0004, False, "RTSSSharedMemoryV2")  # FILE_MAP_READ
        if not h:
            return self._set(-1, 0, None, None)  # RTSS not running
        try:
            p = k32.MapViewOfFile(h, 0x0004, 0, 0, 0)
            if not p:
                return self._set(-1, 0, None, None)
            try:
                sig, ver, entry_size, arr_off, arr_size = struct.unpack_from("<5I", ctypes.string_at(p, 20))
                if sig != 0x52545353:  # 'RTSS'
                    return self._set(-1, 0, None, None)
                has_ring = ver >= 0x00020005 and entry_size >= self.ENTRY_V25
                fg_pid = wt.DWORD()
                ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.GetForegroundWindow(), ctypes.byref(fg_pid))
                best = None  # (t1, fps, pid, entry address)
                for i in range(arr_size):
                    addr = p + arr_off + i * entry_size
                    pid, = struct.unpack_from("<I", ctypes.string_at(addr, 4))
                    if not pid:
                        continue
                    t0, t1, frames, ft = struct.unpack_from("<4I", ctypes.string_at(addr + self.TIME0, 16))
                    if t1 <= t0:
                        continue
                    cand = (t1, 1000.0 * frames / (t1 - t0), pid, addr, ft)
                    if pid == fg_pid.value:
                        best = cand
                        break
                    if best is None or t1 > best[0]:
                        best = cand
                # only trust a non-foreground app if its data is fresh (< 2 s old)
                if best is None or (best[2] != fg_pid.value and (k32.GetTickCount() - best[0]) & 0xFFFFFFFF >= 2000):
                    return self._set(-1, 0, None, None)
                _, fps, pid, addr, ft = best
                ring = None
                if has_ring:
                    raw = ctypes.string_at(addr + self.FT_BUF, 4 * self.FT_LEN + 4)
                    ring = (struct.unpack_from(f"<{self.FT_LEN}I", raw), struct.unpack_from("<I", raw, 4 * self.FT_LEN)[0] % self.FT_LEN)
                return self._set(fps, pid, ring, ft)
            finally:
                k32.UnmapViewOfFile(ctypes.c_void_p(p))
        finally:
            k32.CloseHandle(h)

    def _set(self, fps, pid, ring, ft):
        now = time.time()
        with self.lock:
            self.fps = fps
            if fps < 0:
                return
            if pid != self.pid:  # another game: its frames, its session
                self.pid, self.ring_pos = pid, None
                self.frames.clear()
            ses = self.sessions.setdefault(pid, [now, now])
            if now - ses[1] > self.SESSION_GAP_S:
                ses[0] = now
            ses[1] = now
            new = []
            if ring:
                buf, pos = ring
                if self.ring_pos is not None and pos != self.ring_pos:
                    i = self.ring_pos
                    while i != pos:  # frames written since the last poll, oldest first
                        new.append(buf[i])
                        i = (i + 1) % self.FT_LEN
                    self.ring_moved = now
                self.ring_pos = pos
            if not ring or now - self.ring_moved > 2:
                # No ring buffer (old RTSS) or it isn't being filled: sample the
                # last frame time instead. Rougher, but better than nothing.
                new = [ft] if ft else []
            for us in new:
                if 50 <= us <= 5_000_000:  # 0.2 fps .. 20000 fps; anything else is junk
                    self.frames.append((now, us))
            while self.frames and now - self.frames[0][0] > self.LOWS_S:
                self.frames.popleft()

    def stats(self):
        """(fps, 1% low, 0.1% low, session seconds); -1 where not known."""
        with self.lock:
            if self.fps < 0:
                return -1, -1, -1, -1
            ft = sorted(us for _, us in self.frames)
            session = int(time.time() - self.sessions[self.pid][0])
            fps = self.fps
        def low(pct):  # FPS at the pct % slowest frame time (100 frames for 1 %, 1000 for 0.1 %)
            if len(ft) * pct / 100 < 1:
                return -1
            return 1e6 / ft[min(len(ft) - 1, math.ceil(len(ft) * (1 - pct / 100)))]
        return fps, low(1), low(0.1), session


class Mango(Rtss):
    """Linux stand-in for RTSS: MangoHud (in every Vulkan game, Proton too)
    logs each frame to a CSV in MANGO_DIR (config from install_linux.sh).
    We tail the newest file: a file still growing = a game is running.
    Same stats() as Rtss. Old logs are deleted after a day."""
    DIR = Path.home() / ".local/share/desklink-mangohud"

    def run(self):
        self.file, self.pos, self.cleaned = None, 0, 0.0
        while True:
            try:
                self.poll()
            except Exception as e:
                print(f"MangoHud read failed: {e}")
                time.sleep(1)
            time.sleep(0.25)

    def poll(self):
        now = time.time()
        logs = [f for f in self.DIR.glob("*.csv") if not f.name.endswith("_summary.csv")]
        if now - self.cleaned > 3600:
            self.cleaned = now
            for f in self.DIR.glob("*.csv"):
                if now - f.stat().st_mtime > 86400:
                    f.unlink(missing_ok=True)
        live = max(logs, key=lambda f: f.stat().st_mtime, default=None)
        if live is None or now - live.stat().st_mtime > 2:  # nothing rendering
            with self.lock:
                self.fps = -1
            return
        if live != self.file:
            self.file, self.pos = live, max(0, live.stat().st_size - 65536)  # started mid-game: recent frames only
        with open(live, "rb") as f:
            f.seek(self.pos)
            data = f.read()
        cut = data.rfind(b"\n") + 1  # keep a half-written line for next time
        self.pos += cut
        new = []
        for line in data[:cut].decode("ascii", "replace").splitlines():
            parts = line.split(",")
            try:  # frame rows: fps,frametime(ms),...; header lines fail here
                new.append(float(parts[1]) * 1000)
            except (IndexError, ValueError):
                pass
        game = re.sub(r"_\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d\.csv$", "", live.name)  # session per game name
        with self.lock:
            if game != self.pid:
                self.pid = game
                self.frames.clear()
            ses = self.sessions.setdefault(game, [now, now])
            if now - ses[1] > self.SESSION_GAP_S:
                ses[0] = now
            ses[1] = now
            for us in new:
                if 50 <= us <= 5_000_000:
                    self.frames.append((now, us))
            while self.frames and now - self.frames[0][0] > self.LOWS_S:
                self.frames.popleft()
            last = [us for t, us in self.frames if now - t <= 1.5]
            if last:
                self.fps = 1e6 * len(last) / sum(last)
            elif self.fps < 0:
                self.fps = 0.0


class Mouse:
    """Wireless mouse battery, polled once a minute on its own thread.
    WLmouse (Ying, Beast X, ...; vendor id 0x36A7): the request the WLmouse web
    driver sends, a feature report 00 00 02 02 00 83 on the vendor collection
    (usage page 0xFFFF), answered by a1 00 02 02 00 83 <charging> <battery %>.
    If nothing answers, listen for the mouse's own "03 00 <battery> <charging>"
    heartbeat. Protocol reverse-engineered by @len0c (incconutwo/mouse-battery-tray,
    MIT) for the Beast X; the Ying is assumed to work the same way.
    Needs: pip install hidapi. Close the web driver: it holds the receiver."""
    VID, QUERY, EVERY_S = 0x36A7, [0x00, 0x00, 0x02, 0x02, 0x00, 0x83], 60

    def __init__(self):
        self.battery, self.charging = -1, False

    def run(self):
        try:
            import hid  # noqa: F401
        except ImportError:
            print("mouse battery off: pip install hidapi")
            return
        while True:
            try:
                b, c = self.read()
            except Exception as e:
                print(f"mouse battery read failed: {e}")
                b, c = None, None
            if b is not None:
                self.battery, self.charging = b, c
            elif self.battery >= 0:
                self.battery = -1  # asleep, off or unplugged: say so rather than show an old value
            time.sleep(self.EVERY_S)

    @staticmethod
    def parse(resp):
        for i in range(5, len(resp) - 2):
            if resp[i] == 0x83 and resp[i - 1] == 0x00 and resp[i - 2] == 0x02 and resp[i - 5] in (0xA1, 0xA2):
                if 0 <= resp[i + 2] <= 100:
                    return resp[i + 2], bool(resp[i + 1])
        return None, None

    def read(self, verbose=False):
        """(battery %, charging) or (None, None)."""
        import hid
        devs = hid.enumerate(self.VID)
        if verbose:
            for d in devs:
                print(f"  {d['vendor_id']:04x}:{d['product_id']:04x} if {d.get('interface_number')} "
                      f"usage {d.get('usage_page', 0):04x}:{d.get('usage', 0):04x} {d.get('product_string')!r}")
        vendor = sorted((d for d in devs if d.get("usage_page") == 0xFFFF), key=lambda d: d.get("usage") != 0)
        for d in vendor:
            dev = hid.device()
            try:
                dev.open_path(d["path"])
            except OSError:
                continue
            try:
                try:
                    dev.send_feature_report([0x00] + self.QUERY + [0x00] * (64 - len(self.QUERY)))
                except OSError:
                    pass
                for _ in range(15):
                    time.sleep(0.05)
                    for length in (65, 64):
                        try:
                            resp = list(dev.get_feature_report(0, length))
                        except OSError:
                            continue
                        if verbose and any(resp):
                            print("  reply:", " ".join(f"{x:02x}" for x in resp[:12]))
                        b, c = self.parse(resp)
                        if b is not None:
                            return b, c
            finally:
                dev.close()
        for d in devs:  # no answer: listen for the heartbeat, no writes
            dev = hid.device()
            try:
                dev.open_path(d["path"])
                dev.set_nonblocking(True)
            except OSError:
                continue
            try:
                end = time.time() + 4
                while time.time() < end:
                    r = list(dev.read(64) or [])
                    for off in (0, 1):
                        if len(r) >= off + 4 and r[off] == 0x03 and r[off + 1] == 0x00 and 0 <= r[off + 2] <= 100:
                            return r[off + 2], bool(r[off + 3])
                    time.sleep(0.02)
            except OSError:
                pass
            finally:
                dev.close()
        return None, None


def backup_logs(ser):
    """Copy the board's daily data logs (/log/data/YYYY-MM-DD.csv on its SD
    card) to logs/board/ next to this file. Asks for the newest day already
    here onwards (it was probably still growing); older days are final. Each
    file is written only if it arrived whole, via a temp file, so a cut-off
    transfer never damages the copy already here."""
    BACKUP.mkdir(parents=True, exist_ok=True)
    # daily files are YYYY-MM-DD.csv; events.csv / play_sessions.csv sort after
    # any date, so the board always sends them whole
    have = sorted(p.name for p in BACKUP.glob("*.csv") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.csv", p.name))
    since = have[-1][:-4] if have else "0000"
    ser.write(f"LOGS {since}\n".encode())
    name, size, lines, saved = None, 0, [], 0
    end = time.time() + 120
    while time.time() < end:
        line = ser.readline().decode(errors="replace").rstrip("\r\n")
        if line.startswith("LOGFILE "):
            _, name, size = line.split()
            size, lines = int(size), []
        elif line.startswith("L|") and name:
            lines.append(line[2:])
        elif line.startswith("LOGEND ") and name:
            data = "".join(l + "\n" for l in lines)
            if len(data.encode()) == size:
                tmp = BACKUP / (name + ".part")
                tmp.write_text(data, encoding="utf-8", newline="")
                tmp.replace(BACKUP / name)
                saved += 1
            else:
                print(f"log backup: {name} incomplete ({len(data.encode())} of {size} bytes), kept the old copy")
            name = None
        elif line == "LOGDONE":
            print(f"log backup: {saved} file(s) from {since} on -> {BACKUP}")
            return True
    print("log backup: no answer from the board (old firmware?); will retry")
    return False


def writable(mon, current):
    """Does the monitor accept brightness changes right now? In HDR it doesn't.
    Nudge by 1 % (invisible), read back, restore."""
    probe = current - 1 if current > 0 else current + 1
    ddc(mon, "set_luminance", probe)
    ok = ddc(mon, "get_luminance") == probe
    ddc(mon, "set_luminance", current)
    return ok

def weekly_reports():
    """This week's report (so far) and last week's, from the fresh backup
    (weekly_report.py, -> logs/reports/). A failure never stops the script."""
    try:
        import weekly_report
        weekly_report.build("this")
        weekly_report.build("last")
    except SystemExit:
        pass  # no logs yet
    except Exception as e:
        print(f"weekly report failed: {e!r}")


def background_logging():
    """Without a console (pythonw, the DeskLink shortcut) print() and errors go
    to logs/desklink.log, timestamped; past 2 MB it moves to desklink.old.log."""
    if sys.stdout is not None and "--background" not in sys.argv:
        return
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > 2_000_000:
        LOG.replace(LOG.with_name("desklink.old.log"))
    f = open(LOG, "a", encoding="utf-8", buffering=1)

    class Stamped:
        at_start = True

        def write(self, s):
            for part in s.splitlines(keepends=True):
                if self.at_start:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S  "))
                f.write(part)
                self.at_start = part.endswith("\n")

        def flush(self):
            f.flush()

    sys.stdout = sys.stderr = Stamped()


def single_instance():
    """A second copy (started twice) exits instead of fighting over the port."""
    if not WIN:
        import fcntl
        LOG.parent.mkdir(parents=True, exist_ok=True)
        single_instance.lock = open(LOG.with_name("desklink.lock"), "w")
        try:
            fcntl.flock(single_instance.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("DeskLink is already running; this copy exits")
            sys.exit(0)
        return
    import ctypes
    k = ctypes.windll.kernel32
    single_instance.mutex = k.CreateMutexW(None, False, "Local\\DeskLink")
    if k.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        print("DeskLink is already running; this copy exits")
        sys.exit(0)


def main():
    if "--mouse" in sys.argv:  # test: list the WLmouse HID interfaces and read the battery once
        b, c = Mouse().read(verbose=True)
        print(f"battery {b} %, charging {c}" if b is not None else "no battery reply (web driver open? mouse asleep?)")
        return
    background_logging()
    single_instance()
    import threading, traceback
    rtss, mouse = (Rtss() if WIN else Mango()), Mouse()
    threading.Thread(target=rtss.run, daemon=True).start()
    threading.Thread(target=mouse.run, daemon=True).start()
    print(f"DeskLink started on {PORT}; brightness curve: {describe(load())}")
    while True:  # runs for good: the board can be unplugged or flashed, the monitor off
        try:
            run(rtss, mouse)
        except serial.SerialException as e:
            print(f"board not reachable ({e}); retrying in 10 s")
            time.sleep(10)
        except Exception:
            traceback.print_exc()
            print("unexpected error; restarting in 30 s")
            time.sleep(30)


class KdeMonitor:
    """KDE Plasma 6 (Linux): brightness through KDE's own D-Bus service, which
    does the DDC/CI itself. Then the taskbar slider always shows the real value
    and dragging it is learned like the monitor's buttons. Same calls as a
    monitorcontrol monitor (get/set_luminance, used in a with block)."""
    SVC, ROOT = "org.kde.ScreenBrightness", "/org/kde/ScreenBrightness"

    @classmethod
    def find(cls):
        if WIN:
            return None
        try:
            names = cls._get(cls.ROOT, cls.SVC, "DisplaysDBusNames")
            for n in names:
                if not cls._get(f"{cls.ROOT}/{n}", cls.SVC + ".Display", "IsInternal"):
                    return cls(n)
        except Exception:
            pass
        return None

    @staticmethod
    def _bus(*args):
        import subprocess, json as js
        out = subprocess.run(["busctl", "--user", "--json=short", *args], capture_output=True, text=True, timeout=5, check=True).stdout
        return js.loads(out)["data"] if out.strip() else None

    @classmethod
    def _get(cls, path, iface, prop):
        return cls._bus("get-property", cls.SVC, path, iface, prop)

    def __init__(self, name):
        self.fade = None
        self.path = f"{self.ROOT}/{name}"
        self.max = self._get(self.path, self.SVC + ".Display", "MaxBrightness") or 100
        print(f"brightness via KDE ({name}, {self._get(self.path, self.SVC + '.Display', 'Label')})")

    def hdr(self):
        """Is HDR on (KDE display settings)? Asked at most every 15 s."""
        import subprocess
        now = time.time()
        if now - getattr(self, "hdr_at", 0) > 15:
            self.hdr_at = now
            try:
                out = subprocess.run(["kscreen-doctor", "-o"], capture_output=True, text=True, timeout=5).stdout
                self.hdr_on = bool(re.search(r"HDR:\s*(\x1b\[[0-9;]*m)*\s*enabled", out))
            except Exception:
                self.hdr_on = False
        return self.hdr_on

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_luminance(self):
        return round(100 * self._get(self.path, self.SVC + ".Display", "Brightness") / self.max)

    def set_luminance(self, pct):  # flag 1: no on-screen popup
        self._bus("call", self.SVC, self.path, self.SVC + ".Display", "SetBrightness", "iu", str(round(pct * self.max / 100)), "1")


def run(rtss, mouse):
    """One connection to the board: brightness, game stats, backups. Returns or
    raises when something goes away; main() starts it again."""
    points = load()
    kde = KdeMonitor.find()
    mons = [kde] if kde else get_monitors()
    if kde:
        try:
            kde.fade = get_monitors()[0]
        except Exception:
            kde.fade = None
    if not mons:
        print("no DDC/CI monitor found (enable DDC/CI in the monitor's menu); retrying in 60 s")
        time.sleep(60)
        return
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = PORT, 115200, 1
    ser.dtr = ser.rts = False  # don't reset the board
    ser.open()
    try:
        link(ser, mons, points, rtss, mouse)
    finally:
        ser.close()


def link(ser, mons, points, rtss, mouse):
    last_set = ddc(mons[0], "get_luminance") or 0
    last_change, started, hdr_paused = 0.0, time.time(), False
    locked, last_test = False, 0.0  # True while the monitor ignores brightness (HDR)
    window = []  # (time, lux) for the last 20 s
    next_check = 0.0
    print(f"running on {PORT}, monitor at {last_set} %. Adjust the monitor whenever you like; I learn from it.")
    next_fps = next_mouse = next_backup = 0.0
    while True:
        if time.time() >= next_backup:  # at start, then every 12 h (1 h after a failure)
            ok = backup_logs(ser)
            next_backup = time.time() + (BACKUP_S if ok else 3600)
            if ok:
                weekly_reports()
        if time.time() >= next_fps:  # game stats for the board's split screen, once a second
            next_fps = time.time() + 1
            fps, low1, low01, session = rtss.stats()
            try:
                ser.write(f"FPS {fps:.1f} {low1:.1f} {low01:.1f} {session}\n".encode())
                if time.time() >= next_mouse:
                    next_mouse = time.time() + 10
                    ser.write(f"MOUSE {mouse.battery} {int(mouse.charging)}\n".encode())
            except Exception:
                pass
        line = ser.readline().decode(errors="replace")
        if line.startswith("CO2") and "lux" in line:
            try:
                lux = float(line.split("lux")[1].split()[0])
            except ValueError:
                lux = float("nan")
            if not math.isnan(lux):
                now = time.time()
                window = [(t, v) for t, v in window if now - t < 20] + [(now, lux)]
        if time.time() < next_check or not window:
            continue
        next_check = time.time() + CHECK_S
        lux = statistics.median(v for _, v in window)
        current = ddc(mons[0], "get_luminance")
        if current is None:  # monitor didn't answer this time; try next check
            continue
        hdr = getattr(mons[0], "hdr", None)
        if hdr and hdr():  # KDE HDR on: leave brightness alone, don't learn
            if not hdr_paused:
                print("HDR on; not changing brightness until it's off")
                hdr_paused = True
            last_set = current
            continue
        if hdr_paused:
            print("HDR off; resuming")
            hdr_paused, last_set = False, current
        if locked:  # HDR (or similar) holds brightness: don't learn or set, re-test every 15 min
            if time.time() - last_test > LOCK_TEST_S:  # each test writes twice: keep it rare for the monitor's memory
                last_test = time.time()
                if writable(mons[0], current):
                    print("brightness control is back; resuming")
                    locked, last_set, last_change = False, current, 0.0
            continue
        if abs(current - last_set) >= 2 and time.time() - started < 20:
            # first 20 s: the desktop (KDE) restores its own brightness at login; that isn't you
            print(f"monitor changed to {current} % at startup; not learning from it")
            last_set = current
            continue
        if abs(current - last_set) >= 2:  # changed outside this script
            if not writable(mons[0], current):
                print("monitor ignores brightness changes (HDR on?); pausing, not learning")
                locked, last_test = True, time.time()
                continue
            points = learn(points, lux, current)  # you set it by hand: learn
            last_set, last_change = current, time.time()
            continue
        target = round(curve(points, lux))
        if abs(target - current) > MIN_STEP and time.time() - last_change > MIN_GAP_S:
            n = max(1, abs(target - current) // 2)  # fade in 2 % steps over ~2 s
            step_mon = getattr(mons[0], "fade", None) or mons[0]  # KDE bundles quick changes: fade over DDC/CI
            for i in range(1, n):
                ddc(step_mon, "set_luminance", round(current + (target - current) * i / n))
                time.sleep(2 / n)
            for _ in range(3):  # last step through KDE so the slider shows it; KDE sometimes drops it right after DDC writes
                time.sleep(0.5)
                ddc(mons[0], "set_luminance", target)
                time.sleep(1)
                if mons[0] is step_mon or ddc(mons[0], "get_luminance") == target:
                    break
            if ddc(mons[0], "get_luminance") != target:
                print("monitor ignores brightness changes (HDR on?); pausing, not learning")
                locked, last_test = True, time.time()
                continue
            print(f"{lux:.0f} lux -> {target} % (was {current})")
            last_set, last_change = target, time.time()


if __name__ == "__main__":
    main()
