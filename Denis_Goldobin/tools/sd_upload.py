"""Copy files to the board's SD card over USB (no card reader needed).

Run:  python tools/sd_upload.py [COM18] <local dir> <card dir> [--skip-existing-log]
      e.g. python tools/sd_upload.py sd_card/themes /themes
Close auto_brightness.py first (it holds the port). Uses the firmware's 'U'
command: a header, then 4096-byte chunks, each acknowledged with "K" (USB CDC
has no flow control, so without the handshake bytes would be lost).
"""
import sys, time
from pathlib import Path
import serial

args = sys.argv[1:]
port = args.pop(0) if args and args[0].upper().startswith("COM") else "COM18"
local, remote = Path(args[0]), args[1].rstrip("/")
s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 115200, 5
s.dtr = s.rts = False
s.open()
time.sleep(.5)
s.reset_input_buffer()


def wait_for(prefixes, secs=10):
    end = time.time() + secs
    while time.time() < end:
        line = s.readline().decode(errors="replace").strip()
        if line.startswith(prefixes):
            return line
    return None


t0, total = time.time(), 0
for f in sorted(p for p in (local.rglob("*") if local.is_dir() else [local]) if p.is_file()):
    dest = remote + "/" + (f.relative_to(local).as_posix() if local.is_dir() else f.name)
    data = f.read_bytes()
    s.reset_input_buffer()
    s.write(f"U{dest} {len(data)}\n".encode())
    r = wait_for(("K", "UPFAIL"))
    if r != "K":
        print("refused:", dest, r); continue
    ok = True
    for i in range(0, len(data), 4096):
        s.write(data[i:i + 4096])
        if wait_for(("K", "UPLOADED")) != "K":
            ok = False; break
    print(wait_for(("UPLOADED",)) if ok else f"FAILED {dest}")
    total += len(data)
print(f"{total / 1024:.0f} KB in {time.time() - t0:.0f} s")
