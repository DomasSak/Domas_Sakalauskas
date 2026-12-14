# Desk air monitor (ESP32) and what its data shows

I built a small display for my desk. It shows the room's CO₂, temperature, humidity and light, the weather forecast and a GIF. It is an ESP32-S3 board with a 3.5" touchscreen, a CO₂ sensor (SCD30) and a light sensor (BH1750). It saves a reading about every 30 seconds to an SD card and tries to detect when I air the room. A program on my PC uses the light sensor to set my monitor's brightness and sends game stats to the screen while I play.

![The screen in 8 of the 14 themes: normal layout on the left, game layout on the right](docs/images/themes_1.png)

The other 6 themes: [themes_2.png](docs/images/themes_2.png)

**One-page report:** [report.pdf](report.pdf), built from the results by `analysis/make_report.py`.

**Video:** [the device in use and the analysis run](https://youtu.be/jtLm7AnT1NE)

For the analysis I took one weekend of the logs and asked three questions:

1. Can the data be trusted?
2. How fast does the air in my room get stale, and how fast does airing fix it?
3. Do the device's own features (airing detection, auto brightness) work?

By airing I mean opening the window or the door. The board can't tell which one, but a big temperature drop usually means the window.

## Main results

| Topic | Result |
|---|---|
| Sampling | A reading every 33 s instead of 30 s; 97 % of the weekend covered |
| Noise | CO₂ readings jump by only about 1.5 ppm (the stated accuracy is ±30 ppm) |
| CO₂ level | Above 1000 ppm 40 % of the time; with someone in the room it rises about 130 ppm per hour |
| Airing | The air is replaced about 29 times faster while airing; the extra CO₂ halves in about 8 min |
| Cooling | A 12-minute airing removed 79 % of the extra CO₂ for 1.8 °C; hour-long ones cost about 3 °C |
| Airing detection | Catches the fast airings, misses slow ones, and logs the end about 6 min late |
| Brightness curve | About +33 % brightness for 10× more light, but my own settings vary a lot around it |

## Part 1: Can the data be trusted?

- **Sampling.** The sensor is set to measure every 30 s, but the readings come every 33 s on average, probably because its internal timer is a bit slow. There are a few short gaps and one gap of an hour on Saturday, so 97 % of the weekend is covered. One reading after a restart had a wrong time, so I removed it.
- **Noise.** Compared with a 10-minute rolling median, CO₂ readings scatter by about 1.5 ppm (robust standard deviation). The datasheet accuracy is ±30 ppm, but that is about the absolute level, which depends on calibration. So changes over time can be trusted more than the exact number. Temperature scatters by only 0.015 °C.
- **Light.** The room is dark (under 1 lux) 65 % of the time and brighter than 100 lux only 10 % of the time. Light and temperature are not correlated (r = −0.17), so sunlight doesn't seem to warm up the sensor.

Tables: [sampling](results/part1_sampling.csv), [gaps](results/part1_gaps.csv), [noise](results/part1_noise.csv), [light](results/part1_light.csv)

## Part 2: Stale air and airing

![CO₂ and temperature over the weekend, airings in blue](results/fig1_weekend.png)

CO₂ climbs while someone is in the closed room and falls quickly during airings (blue), when the temperature drops too.

| Day | Mean CO₂ | Max CO₂ | Time over 1000 ppm | Time over 2000 ppm |
|---|---|---|---|---|
| Fri | 1036 ppm | 1982 ppm | 34 % | 0 % |
| Sat | 969 ppm | 1808 ppm | 34 % | 0 % |
| Sun | 1075 ppm | 2061 ppm | 51 % | 1.2 % |
| All | 1028 ppm | 2061 ppm | 40 % | 0.4 % |

The limits are from the German Environment Agency (UBA): under 1000 ppm is fine, 1000–2000 ppm is elevated, over 2000 ppm is too high.

To get numbers out of the curves, I treat the room as one well-mixed box:

dC/dt = G − k (C − 420)

C is the CO₂ level, 420 ppm is the outdoor level, G is the CO₂ people add (ppm/h) and k is how many times per hour the room's air is replaced.

- **Room closed, someone inside:** CO₂ rises almost in a straight line, by a median of 132 ppm/h (12 periods). From fresh air it reaches 1000 ppm in about 4–5 hours.
- **Room closed, nobody inside:** G = 0, so CO₂ slowly falls towards 420 ppm. Fitting an exponential gives k = 0.19 per hour: the closed room replaces about a fifth of its air per hour.
- **Airing:** the same fit on the first 10 minutes of each airing gives a median k = 5.5 per hour, 29 times faster. The extra CO₂ halves in about 8 minutes, so 10 minutes of airing removes about 60 % of it.

So airing for 10 minutes every 3 hours would keep CO₂ roughly between 700 and 1100 ppm.

![Left: extra CO₂ left after the start of each airing. Right: CO₂ removed against temperature drop for each airing](results/fig2_airings.png)

**Cooling.** In November airing also cools the room (right plot). Airings under 20 minutes cost 0–1.8 °C; the best one removed 79 % of the extra CO₂ in 12 minutes for 1.8 °C, and the room warmed back up within 25 minutes. The two hour-long airings cost 2.6–3.1 °C, although most of the CO₂ is already gone after about 15 minutes. The airings with almost no temperature drop were probably the door. In short: a short airing with the window wide open works best.

Tables: [daily summary](results/part2_summary_by_day.csv), [airing fits](results/part2_airing_decay.csv), [closed-room trends](results/part2_closed_window_trends.csv), [cooling](results/part2_airing_heat_cost.csv)

## Part 3: Do the device's features work?

**Airing detection.** The board counts an airing when CO₂ drops by at least 80 ppm within about 1.5 minutes, starting from at least 650 ppm. To check it, I looked for every drop of at least 60 ppm over about 3 minutes and found 13. The board logged 8 of them, all real airings. The other 5 were slower drops; four had no temperature drop, so they were probably the door being opened. So the board catches the fast airings (mostly the window) and misses the slow ones (mostly the door).

The board ends an airing once CO₂ has been rising again for a few minutes. Taking the lowest CO₂ point as the real end, the logged end is about 6 minutes late (median 5.6 min). That is why Part 2 only uses the first 10 minutes of each airing.

![The learned brightness curve: my settings as dots and the fitted line](results/fig3_brightness.png)

**Brightness curve.** Every time I change the monitor brightness by hand, the PC program saves the light level and my setting (one point per light level, newer ones replace older ones). It then fits a line through the points:

brightness = 32.6 × log₁₀(1 + lux) − 7.0, limited to 0–100 %

That is about +33 % brightness for every 10× more light, 0 % below about 1 lux and 100 % above about 1,900 lux. But my settings are on average 14 % away from the line, and in the dark I chose 20 %, 10 % and 0 % at different times. More points in dim light would make the curve better.

Tables: [CO₂ drops](results/part3_co2_drops.csv), [brightness points](results/part3_brightness_points.csv), [brightness over the weekend](results/part3_brightness_weekend.csv)

## Limitations

- Only one weekend in one room in November; other seasons and situations will give different numbers.
- The room is not really one well-mixed box. Outdoor air can reach the sensor first, so the fastest airing rates are probably too high.
- There was no reference device, so Part 1 shows how consistent the sensors are, not how accurate. The light sensor's dome also makes the light readings lower.
- The 60 ppm / 3 min limit for the drop search in Part 3 is my own pick; a different limit would find more or fewer drops.

## Data

- [`data/weekend.csv`](data/weekend.csv): 7,603 readings from Friday 00:00 to Sunday 24:00: CO₂ (ppm), temperature (°C), humidity (%), light (lux).
- [`data/airings_weekend.csv`](data/airings_weekend.csv): the 8 airings the board detected that weekend.
- [`tools/brightness_points.json`](tools/brightness_points.json): the brightness points saved by the PC program (lux, brightness %).
- This repository includes one weekend of the logs (Friday to Sunday, November 2026), with dates removed. The full raw logs are not included.
- Columns, units and notes: [data/README.md](data/README.md).

## How to run

Python 3.12 or newer (the pinned numpy needs it). From the root of the cloned repository (on a Mac, type `python3` and `pip3`):

```
cd Denis_Goldobin
pip install -r requirements.txt
python analysis/run_all.py
```

This runs all three parts, saves the figures and tables to `results/` and rebuilds `report.pdf` from them. Each part can also run on its own (`analysis/part1_data_quality.py`, `part2_room_air.py`, `part3_device_features.py`); `analysis/common.py` has the loading and cleaning. The analysis only needs pandas, numpy and matplotlib; the other packages in `requirements.txt` are for the PC program.

The rest of the folder needs the hardware: the firmware runs on the board, and the PC tools talk to it over USB.

## The device

| Path | What it is |
|---|---|
| `desk_display/` | Firmware (Arduino sketch). `fonts.h` and `icons.h` are generated files |
| `bringup/` | First hardware test: PSRAM/flash size, I²C scan, sensor readings over serial |
| `tools/auto_brightness.py` | PC program: monitor brightness from lux, game stats to the board, log backup |
| `tools/weekly_report.py` | Weekly HTML report from the board's raw logs (needs the full logs, which are not included) |
| `tools/export_weekend.py` | Exports one weekend of the raw logs to `data/` |
| `tools/desklink/` | Source of the small Windows launcher that runs `auto_brightness.py` in the background |
| `tools/install_linux.sh` | Linux setup for the PC program (permissions, venv, systemd user service) |
| `tools/make_themes.py` | Draws the 14 theme backgrounds for the SD card (`sd_card/themes/`, about 8 MB, not committed) |
| `tools/prepare_media.py`, `tools/sd_upload.py` | GIF preparation for the screen; file upload to the SD card over serial |
| `tools/logs/README.md` | Format of the raw logs the board writes |
| `sd_card/config.example.txt` | Settings template (WiFi, forecast spot, time zone, location) |
| `docs/` | Hardware notes and pictures |
| `FLASHING.md` | Step-by-step build, flash and SD card setup |

**Hardware:** ESP32-S3 3.5" display board (LCDWIKI / Heemol, same design as the Freenove FNK0104N) with 8 MB PSRAM, 16 MB flash, a 320×480 ST77922 touch display and microSD; a Sensirion SCD30 (CO₂, temperature, humidity, I²C 0x61) and a BH1750 light sensor (I²C 0x23) on SDA IO38 / SCL IO39. Details: [docs/hardware.md](docs/hardware.md).

**Firmware:** Arduino IDE or arduino-cli, board "ESP32S3 Dev Module" with OPI PSRAM and 16 MB flash. All steps are in [FLASHING.md](FLASHING.md). Copy `sd_card/config.example.txt` to the SD card as `config.txt` and fill it in.

**PC program:** `python tools/auto_brightness.py COM18`, where COM18 is the board's serial port on my PC (yours will be different). It works on Windows and Linux (`bash tools/install_linux.sh` sets it up as a service). It changes the monitor's brightness over DDC/CI only when the target differs by more than 5 %, at most every 15 seconds, in small 2 % steps, using the median light of the last 20 seconds so a passing hand doesn't count. While the monitor is in HDR it leaves the brightness alone, and on KDE it goes through the desktop's own brightness setting so the taskbar slider stays in sync. Only one copy runs at a time, and it keeps retrying while the board is unplugged.

## What the screen shows

- **Air card (top right):** CO₂ in big digits (the mean of the last 2 minutes), temperature, humidity and light, and a graph of the last hours. The colours change at 1200 ppm (time to air the room) and at 2000 ppm. One line predicts when CO₂ will reach 1200 ppm at the current trend ("1200 in ~31 min"). During an airing it shows how long it has been going and how much CO₂ has dropped ("airing 6 min, -420").
- **GIF box (top left):** plays GIFs and JPEG pictures from the `media` folder on the SD card (your own; none are included, `tools/prepare_media.py` resizes them), with the clock and date under it. A tap shows the next one; holding it for a moment switches to full screen, and holding anywhere switches back.
- **Themes:** 14 designs; tapping the air card switches to the next one.
- **Screen brightness:** the board dims its own backlight with the room light (15 % in the dark, full brightness from about 1,100 lux), and a blue-light filter keeps the colours slightly warm, warmer from 19:00 to 07:00. A short press on the BOOT button turns the screen off (a tap wakes it), holding it for 1 s switches the theme.
- **Logging:** every reading, every airing and events like restarts are saved to the SD card. The PC program copies them to the PC every 12 hours, and `tools/weekly_report.py` turns them into a weekly report.

## Weather forecast

The bottom half of the screen shows the forecast for the spot set in `config.txt` (from Windguru). Tapping it switches between three views, and after 2 minutes it goes back to the first one:

- **Next hours:** the next 6 hours with big icons, temperature, cloud cover and rain.
- **Today:** the whole day hour by hour (after 22:00 it shows tomorrow).
- **Next days:** the next 6 days.

![The three weather views: next hours, today, next days](docs/images/weather_views.png)

The board works out sunrise and sunset itself from the location in `config.txt`, so night hours get a moon icon. Snow (rain at +1 °C or colder) and fog (humidity 97 % or more without rain) are worked out from the forecast numbers. A wind badge appears when it gets windy (gusts from 35 km/h or wind from 25 km/h), and turns red for gusts from 50 km/h.

## Game mode

![The same theme in the normal layout (left) and the game layout (right)](docs/images/game_mode.png)

When I play, the bottom half of the screen switches from the weather forecast to game stats.

- **Detecting a game:** once a second the PC program reads the frame times that RivaTuner Statistics Server (RTSS) records for the game in the foreground. On Linux, MangoHud logs every frame to a file and the program reads that instead.
- **What it sends:** FPS, 1 % and 0.1 % lows, and how long the game has been running.
- **What the screen shows:** a session timer instead of the clock, a big FPS number with the lows and an FPS graph, the wireless mouse's battery, how much CO₂ and temperature changed since the game started, and a small bar of this week's play time.
- **After the game:** the forecast comes back. After games of 5 minutes or more, a summary card is shown for 2 minutes (a tap closes it).

## Progress

| Date (2026) | Step |
|---|---|
| 8 Oct | Hardware bring-up: PSRAM, flash, I²C scan, SCD30 and BH1750 readings |
| 9 Oct | Display bring-up with Freenove's ST77922 setup |
| 17 Oct | Themed dashboard; data logging to the SD card starts |
| 18 Oct | Airing detection from the CO₂ curve |
| 22 Oct | Weekly report |
| 31 Oct | Linux port of the PC program |
| Dec | Analysis: data quality, room air, device features |

## Credits

- Display driver and touch: Freenove ESP32-S3 Display examples and libraries (FNK0104N: TFT_eSPI fork with the ST77922 driver, TJpg_Decoder).
- Libraries: AnimatedGIF (Larry Bank), Sensirion I2C SCD30, BH1750 (Christopher Laws), ArduinoJson (Benoit Blanchon). PC side: pyserial, monitorcontrol, hidapi, pandas, numpy, Pillow, matplotlib.
- Data for the screen: weather forecast from Windguru, through the same request its website uses (not an official API); game FPS from RivaTuner Statistics Server (Windows) and MangoHud (Linux).
- Theme backgrounds use VT323 and Share Tech Mono (`tools/fonts/`, SIL Open Font License).
- Fonts in `fonts.h`: Jost, Barlow Condensed, Libre Baskerville, Share Tech Mono, Orbitron, Nunito, Manrope, VT323 and Inter (Google Fonts, SIL Open Font License).
- CO₂ limits: German Environment Agency (UBA). Sensor accuracy: Sensirion SCD30 datasheet.

## AI use

I used Claude (Anthropic), an AI assistant, for the firmware, the PC tools and the analysis scripts. It wrote most of the code and helped write this README. I decided what the device and the analysis should do, made the design choices, tested everything on the hardware and checked the results.
