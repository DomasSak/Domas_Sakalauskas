# Flashing the desk display and setting up WiFi

You do this once now, and again only when the firmware changes. Takes ~15 minutes.

## 1. Put the files in place

1. Get the project folder (this repository).
2. Make the theme backgrounds: `python tools\make_themes.py` (needs Pillow and numpy, takes about 15 s). It writes `sd_card\themes\`: one folder per theme, 14 themes, each with `normal.raw` and `game.raw`.
3. Put the board's **microSD card** in your PC (USB card reader).
4. Copy to the **root** of the SD card:
   - `sd_card\themes\` (the whole `themes` folder)
   - `sd_card\config.example.txt`, renamed to `config.txt`
   Your existing `media\` and `log\` folders on the card stay as they are.
5. Open `config.txt` **on the SD card** in Notepad and fill in:
   - `wifi_ssid` / `wifi_password`: your WiFi. It must be **2.4 GHz** (the ESP32 can't see 5 GHz-only networks). Mind upper/lower case.
   - `windguru_spot`: the number at the end of your spot's address, e.g. `https://www.windguru.cz/201` → `201`.
   - `spot_name`: whatever you want shown next to the wind.
6. Optional, for the sharpest GIFs: re-run `python tools\prepare_media.py` and copy its output to `media\` on the card again. The GIF box is now 216×160; older 240-wide GIFs still work, just slightly shrunk.
7. Put the SD card back in the board.

## 2. Arduino IDE (once)

You already built for this board, so most of this is set. Check:

1. **Tools → Board → esp32 → ESP32S3 Dev Module**, and in the same Tools menu:
   - USB CDC On Boot: **Enabled**
   - Flash Size: **16MB (128Mb)**
   - Partition Scheme: **16M Flash (3MB APP/9.9MB FATFS)**
   - PSRAM: **OPI PSRAM**
   - Upload Speed: 921600
2. **One new library:** Sketch → Include Library → Manage Libraries → search **ArduinoJson** (by Benoit Blanchon) → Install (version 7.x).
   You should already have: TFT_eSPI and TJpg_Decoder (Freenove's copies from `ref\Libraries\FNK0104N`), AnimatedGIF, Sensirion I2C SCD30 (+ Sensirion Core), BH1750. If the build says one is missing, install it the same way.
3. ESP32 board package: Tools → Board → Boards Manager → "esp32" by Espressif. I built and tested with **3.3.12**; any 3.3.x should do.

## 3. Upload

1. **Close `auto_brightness.py`** if it's running (it holds the COM port, and the upload would fail).
2. Plug the board in with USB-C. Tools → Port → pick its COM port (COM18 on your PC before).
3. File → Open → `desk_display\desk_display.ino`.
4. Click **Upload** (the → arrow). Compiling takes a minute or two the first time.
5. If the build stops with `Set Tools > USB CDC On Boot > Enabled` (or `> PSRAM > OPI PSRAM`), that setting in the Tools menu is wrong; fix it and Upload again. The note "Multiple libraries were found for SD.h" is harmless.
6. If it says it can't connect: hold **BOOT**, tap **RESET**, release **BOOT** (this is "download mode"), then click Upload again. When it finishes, press **RESET** once.

## 4. Check it works

Open Tools → Serial Monitor (115200 baud). After a reset you should see, within ~20 s:

```
config: wifi "YourWifiName", windguru spot 201 model 3
theme: ds
wifi: connected, ip 192.168.x.x
weather: 16 hours for today, wind 14 kn G19 247 deg
  07:00    6 C  cloud  90 %  rain 0.0 mm
  ...
```

- `weather: connecting to wifi...` for longer than a minute: wrong name/password, or 5 GHz WiFi.
- `weather: windguru http 403` (or another number): Windguru refused the request. Its endpoint is unofficial and may have changed; see `fetchWeather()` in `net.h`.
- `theme: /themes/ds/game.raw missing`: the `themes` folder isn't in the SD card's root.
- Type `w` and Enter in the Serial Monitor to fetch the weather again right away.

Close the Serial Monitor before starting `auto_brightness.py` again.

## 5. Using it

| Action | Does |
|---|---|
| Tap the GIF | next GIF or picture |
| Tap the lower half | next weather view: next hours, today, next days (back to next hours after 2 min); closes the game summary card |
| Tap the air card (top right) | next theme (14: ds, disco, nothing, acidwave, y2k, kdesign, dreamscape, halftone, hyperbloom, swiss, surreal, thermal, vaporwave, ascii), remembered after restarts |
| Hold the GIF (0.7 s) | full-screen GIF; hold anywhere to go back |
| BOOT short press | screen off / on (everything keeps running; a tap also wakes it) |
| BOOT hold 1 s | next theme |

While a game runs (with `auto_brightness.py` running on the PC) the bottom strip shows FPS, lows, session time and mouse battery; otherwise it shows the weather forecast (the "today" view shows tomorrow after 22:00).

If taps on the air card switch the GIF instead of the theme, the touch coordinates may be rotated on your board: the Serial Monitor prints `touch at x,y` for every tap. Tap the four corners and use those values to fix the mapping in the firmware. Holding BOOT for 1 s always works.

## Serial commands (Serial Monitor, then Enter)

`T` next theme · `K5` theme 5 · `V` next weather view · `w` fetch weather now · `n` next GIF · `f` full screen · `l` list media files · `b50` backlight 50 % (`ba` = auto) · `S` SCD30 settings · `r` uptime / memory

Commands that change the sensor or delete data start with `!` so they can't be sent by accident: `!X` clear the CO2 graph history · `!c420` recalibrate the SCD30 to 420 ppm (only with the sensor in fresh outdoor air) · `!o60` temperature offset 0.60 °C · `!A120` altitude 120 m · `!m30` measurement interval 30 s. The last four are stored on the sensor.
