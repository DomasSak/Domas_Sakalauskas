"""Write fake Oura files with KNOWN effects, to check that the pipeline finds them.

Built in: after a hard day, HRV 8 ms lower and RHR 2 bpm higher the next night; on
06:00-practice days I wake at about 05:20 instead of 07:30; every Saturday night HRV
3 ms lower whether I train or not (a weekday effect the holiday control must remove);
no training effect in the holiday; naps and dozing before bed that must not replace
the main night; a fever on the four nights ending 3-6 March 2026 (skin +1.2 deg C,
HRV -15 ms, RHR +6 bpm, breathing +1.5/min, lowest heart rate at 80% of the night).
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

HARD_HRV, HARD_RHR, SAT_HRV = -8.0, 2.0, -3.0
FEVER = [date(2026, 3, 3) + timedelta(days=k) for k in range(4)]   # wake-up dates
USUAL = {0: "double", 1: "hard", 2: "double", 3: "hard", 4: "double", 5: "hard", 6: "rest"}


def write(raw_dir, start=date(2025, 11, 29), end=date(2026, 12, 5),
          brk=(date(2026, 7, 13), date(2026, 8, 16)), seed=1):
    rng = np.random.default_rng(seed)
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    sleep, workouts = [], []
    n_days = (end - start).days + 1
    for i in range(n_days + 1):
        d = start + timedelta(days=i)          # the day; the night after it ends on d + 1
        in_break = brk[0] <= d <= brk[1]
        kind = "break" if in_break else USUAL[d.weekday()]
        nxt = d + timedelta(days=1)
        next_kind = "break" if brk[0] <= nxt <= brk[1] else USUAL[nxt.weekday()]

        hrv = 70 + 5 * np.sin(i / 58) + rng.normal(0, 4)
        rhr = 48 + rng.normal(0, 1.2)
        if kind == "hard":
            hrv += HARD_HRV
            rhr += HARD_RHR
        if d.weekday() == 5:
            hrv += SAT_HRV
        temp = rng.normal(0, 0.12)
        breath = 12.8 + rng.normal(0, 0.2)
        low_at = 0.5                       # heart rate lowest halfway through a normal night
        if nxt in FEVER:
            temp, hrv, rhr = 1.2 + rng.normal(0, 0.1), hrv - 15, rhr + 6
            breath, low_at = breath + 1.5, 0.8   # faster breathing, lowest point late in the night
        wake_h = 5.33 if next_kind == "double" else 7.5
        wake = datetime(nxt.year, nxt.month, nxt.day) + timedelta(hours=wake_h + rng.normal(0, 0.2))
        bed = datetime(d.year, d.month, d.day, 22, 45) + timedelta(hours=rng.normal(0, 0.4))
        tz = "+03:00" if 3 < d.month < 11 else "+02:00"
        total = (wake - bed).total_seconds() * 0.9
        n5 = int((wake - bed).total_seconds() // 300)            # one heart-rate value per 5 minutes
        x = np.linspace(0, 1, n5)
        curve = rhr + 20 * np.abs(x - low_at) + rng.normal(0, 0.3, n5)
        sleep.append({
            "id": f"s{i}", "type": "long_sleep", "day": nxt.isoformat(),
            "bedtime_start": bed.isoformat() + tz, "bedtime_end": wake.isoformat() + tz,
            "total_sleep_duration": int(total), "average_hrv": int(round(hrv)),
            "lowest_heart_rate": int(round(rhr)), "average_heart_rate": rhr + 6,
            "average_breath": round(float(breath), 2),
            "heart_rate": {"interval": 300.0, "items": [round(float(v), 1) for v in curve],
                           "timestamp": bed.isoformat() + tz},
            "efficiency": 88, "latency": int(900 + rng.normal(0, 200)) + (600 if i % 9 == 0 else 0),
            "readiness": {"score": 80, "temperature_deviation": round(float(temp), 2)},
        })
        if i % 9 == 0:  # an afternoon nap that must be ignored
            nap = datetime(d.year, d.month, d.day, 15, 0)
            sleep.append({"id": f"n{i}", "type": "sleep", "day": d.isoformat(),
                          "bedtime_start": nap.isoformat() + tz,
                          "bedtime_end": (nap + timedelta(minutes=40)).isoformat() + tz,
                          "total_sleep_duration": 2000, "average_hrv": 20, "lowest_heart_rate": 60,
                          "average_heart_rate": 65, "efficiency": 80, "latency": 300, "readiness": None})
        if i % 13 == 0:  # dozing off on the sofa right before bed: part of the night, not a nap
            doze = bed - timedelta(minutes=45)
            sleep.append({"id": f"z{i}", "type": "sleep", "day": d.isoformat(),
                          "bedtime_start": doze.isoformat() + tz,
                          "bedtime_end": (doze + timedelta(minutes=30)).isoformat() + tz,
                          "total_sleep_duration": 1500, "average_hrv": 20, "lowest_heart_rate": 60,
                          "average_heart_rate": 65, "efficiency": 80, "latency": 300, "readiness": None})
        # Oura detects about two thirds of the swims.
        starts = {"double": [6, 17], "hard": [8] if d.weekday() == 5 else [17]}.get(kind, [])
        for h in starts:
            if rng.random() < 0.65:
                s = datetime(d.year, d.month, d.day, h, 5)
                workouts.append({"id": f"w{i}{h}", "activity": "swimming", "intensity": "moderate",
                                 "source": "confirmed", "day": d.isoformat(),
                                 "start_datetime": s.isoformat() + tz,
                                 "end_datetime": (s + timedelta(minutes=90)).isoformat() + tz})
    for name, rows in [("sleep", sleep), ("workout", workouts),
                       ("rest_mode_period", [{"id": "r1", "start_day": "2026-02-10", "end_day": "2026-02-13"}])]:
        (raw_dir / f"{name}.json").write_text(json.dumps({"data": rows}), encoding="utf-8")


if __name__ == "__main__":
    write(Path(__file__).resolve().parent / "fake_raw")
