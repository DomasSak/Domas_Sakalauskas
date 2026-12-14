# Desk monitor data logs

This describes the raw logs the board writes to its SD card (`/log/data/`). The logs themselves are **not included in this repository**; one weekend of them, with dates removed, is in `data/` (see `data/README.md`).

On my PC, `auto_brightness.py` copies them into `tools/logs/board/` when it starts and every 12 h after that (1 h after a failed try). `tools/export_weekend.py` and `tools/weekly_report.py` read them from there.

- Daily files are final once their day is over.
- Today's file, `events.csv` and `play_sessions.csv` are copied whole each time.
- A file is replaced only when it arrives complete.

All files are UTF-8 CSV with a header row. An empty field means the value was not known.

## Timestamps

- `time` columns are ISO 8601 local time with the UTC offset, e.g. `2026-01-31T14:03:30+0200`.
- `unix` columns are seconds since 1970 (UTC).
- Use `unix` for arithmetic, since it doesn't jump at daylight-saving changes.
- Rows are written only once the board's clock is set over NTP, a few seconds after boot with WiFi. Readings from before that are not logged.

## `YYYY-MM-DD.csv`: sensor readings, one file per local day

There is one row per SCD30 measurement, every 30 s (the sensor's interval; see `events.csv` for changes).

| column | unit | notes |
|---|---|---|
| time, unix | | when the reading was taken |
| co2_ppm | ppm | raw single SCD30 reading (the screen shows a 4-reading mean) |
| temp_c | °C | SCD30, with the sensor's temperature offset already applied (see events) |
| rh_pct | % | SCD30 relative humidity (also corrected by the offset) |
| lux | lx | BH1750, uncorrected; the domed module reads low |
| gaming | 0/1 | 1 while the PC reports a running game |
| session_s | s | seconds into that game session (empty when not gaming) |

## `events.csv`: things that explain steps in the data

Columns: `time, unix, event, detail`.

| event | detail |
|---|---|
| boot | reset reason (power on, software, crash, watchdog, brownout, usb), firmware build date, whether each sensor and the SD card were found |
| frc | forced CO2 recalibration and its reference ppm; CO2 values shift at this point |
| temp_offset | new SCD30 temperature offset; temp_c and rh_pct shift at this point |
| interval | new measurement interval |
| altitude | new altitude compensation |
| history_cleared | graph history reset (the daily files are kept) |

Events that happen before the clock is set are written once it is, with their real time.

## `play_sessions.csv`: one row per game session, when it ends

| column | unit | notes |
|---|---|---|
| start_time, start_unix | | session start |
| end_time, end_unix | | when the PC stopped reporting the game |
| duration_s | s | sessions shorter than 60 s are skipped |
| co2_start_ppm, co2_end_ppm | ppm | displayed (4-reading mean) CO2 at start and end |
| temp_start_c, temp_end_c | °C | room temperature at start and end |

## `airings.csv`: one row per detected airing (window or door opened)

The board spots an airing as a CO2 drop of 80 ppm or more within about 1.5 min, starting from 650 ppm or more. Normal readings move less than 35 ppm/min. It counts the airing as over once CO2 has been rising for about 3 min (at least 3 ppm/min and 30 ppm above the minimum). So `end_time` comes a few minutes after the actual closing (median 5.6 min in the analysed weekend, see Part 3 of the main README). An airing longer than 90 min ends as `timeout`.

| column | unit | notes |
|---|---|---|
| start_time, start_unix | | the last reading before the drop |
| end_time, end_unix, duration_s | | see above for the detection delay |
| co2_start_ppm, co2_min_ppm, co2_end_ppm | ppm | raw readings: before, lowest, at detection of the end |
| temp_start_c, temp_min_c | °C | |
| rh_start_pct, rh_min_pct | % | |
| cue, cue_after_s | | when the board judged the airing had done its job, and why. `fresh`: CO2 ≤ 650. `cold`: 2 °C cooler. `aired`: CO2 no longer falling after 8 min. Empty if none. |
| end_reason | | `co2 rising` (closed again) or `timeout` |

The first drop is often a plume of outdoor air hitting the sensor, so `co2_min_ppm` can briefly be lower than the room average.

## Weekly reports: `tools/logs/reports/<year>-W<week>.html` (not included)

`python tools/weekly_report.py [last | this | YYYY-MM-DD]` builds a self-contained page for one Monday–Sunday week. auto_brightness.py also refreshes this and last week's report after each backup. Add `#light` or `#dark` to the address to force a theme.

The play-session table there joins sessions under 3 min apart (the PC's FPS stream sometimes pauses mid-game), drops duplicate rows, and leaves out sessions under 5 min.

## Session pictures (on the SD card only)

`/log/sessions/YYYY-MM-DD_HHMM.bmp` is the session report card (480x136) shown after each game of 5+ min. These aren't part of the PC backup; copy them from the card if you want them.

## Sensor setup (for interpreting the data)

- **SCD30:** NDIR CO2 sensor. Forced recalibration to 420 ppm outdoors (a `frc` event marks each one). Altitude compensation 120 m. Automatic self-calibration is on.
- **Measurement interval:** 30 s.
- **Temperature offset:** 0.6 °C (a `temp_offset` event marks each change).
- **Older data:** `/log/readings.csv` on the card is the older one-line-a-minute log without timestamps. It's used only to refill the screen's graph after a reboot.

## Loading in pandas

```python
import pandas as pd, glob
df = pd.concat(pd.read_csv(f) for f in sorted(glob.glob("board/????-??-??.csv")))
df["time"] = pd.to_datetime(df["unix"], unit="s", utc=True).dt.tz_convert("Europe/Vilnius")  # your time zone
```
