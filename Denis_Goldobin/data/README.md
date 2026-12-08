# Dataset: one weekend of room air readings

This repository includes one weekend of the logs (Friday to Sunday, November 2026), with dates removed. The full raw logs are not included.

Both files are built from the board's raw logs by `tools/export_weekend.py`. The raw log format the board writes is described in `tools/logs/README.md`.

All files are UTF-8 CSV with a header row. An empty field means the value was not known. Times are local time (EET, UTC+2; no daylight-saving change during the weekend).

## `weekend.csv`: sensor readings

One row per SCD30 measurement, every 30 s. Rows are as logged, with no cleaning; gaps mean the board was off or rebooting.

| column | unit | notes |
|---|---|---|
| day | | `Fri`, `Sat` or `Sun` |
| time | HH:MM:SS | local time of the reading |
| t_h | h | hours since Friday 00:00 local time |
| co2_ppm | ppm | raw single SCD30 reading (the screen shows a 4-reading mean) |
| temp_c | °C | SCD30, with the sensor's temperature offset (0.6 °C) already applied |
| rh_pct | % | SCD30 relative humidity, also corrected by the offset |
| lux | lx | BH1750, uncorrected; the domed module reads low |

## `airings_weekend.csv`: detected airings (window or door opened)

One row per airing that started during the weekend.

The board spots an airing as a CO2 drop of 80 ppm or more within about 1.5 min, starting from 650 ppm or more (normal readings move less than 35 ppm/min). It counts the airing as over once CO2 has been rising for about 3 min (at least 3 ppm/min and 30 ppm above the minimum), so the logged end comes a few minutes after the actual closing (a median of 5.6 min that weekend, see the main README). An airing longer than 90 min ends as `timeout`.

| column | unit | notes |
|---|---|---|
| day | | `Fri`, `Sat` or `Sun` |
| start_time | HH:MM:SS | the last reading before the drop |
| duration_s | s | to the detected end (see the delay above) |
| co2_start_ppm, co2_min_ppm, co2_end_ppm | ppm | raw readings: before, lowest, at detection of the end |
| temp_start_c, temp_min_c | °C | |
| rh_start_pct, rh_min_pct | % | |
| cue, cue_after_s | –, s | when the board judged the airing done, and why. `fresh`: CO2 ≤ 650. `cold`: 2 °C cooler. `aired`: CO2 no longer falling after 8 min. Empty if none. |
| end_reason | | `co2 rising` (window or door closed) or `timeout` |

The first drop is often a plume of outdoor air hitting the sensor, so `co2_min_ppm` can briefly be lower than the room average.

## Sensor setup

- **SCD30** NDIR CO2 sensor: forced recalibration to 420 ppm outdoors, altitude compensation 120 m, automatic self-calibration on, 30 s interval.
- **BH1750** light sensor under a diffuser dome: lux values are lower than the true illuminance.
