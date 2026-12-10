# Hardware

## Board

LCDWIKI / Heemol "3.5inch ESP32-S3 Display", the same design as the Freenove FNK0104N.

| Part | Details |
|---|---|
| MCU | ESP32-S3R8: 8 MB OPI PSRAM in the package, 16 MB flash (ZB25VQ128) |
| Display | 3.5", 320×480, ST77922 driver, RGB565. Used in landscape (480×320). Backlight PWM on IO41 |
| Touch | FT6336, capacitive, I²C at 0x38 |
| Audio | ES8311 codec (0x18) with a speaker connector and a MEMS microphone. Not used; the mic is never read |
| Storage | microSD slot, 4-bit SD_MMC: CMD IO4, CLK IO5, D0 IO6, D1 IO7, D2 IO2, D3 IO3 |
| Other | RGB LED on IO40 (switched off at boot, unused), battery connector, BOOT and RESET buttons |
| USB | USB-C to the S3's native USB (CDC); no USB-UART chip and no driver needed on Windows 10/11 |

### Connectors (from the silkscreen)

- **I²C:** SDA IO38, SCL IO39, GND, 3.3 V. The sensors connect here.
- **Expansion:** IO45, IO46, GND, 3.3 V. Both pins are strapping pins: use them only as outputs and never pull them high at boot. No ADC-capable pins are exposed.
- **UART:** RXD, TXD, GND, 5 V. Not used.

## Sensors (on the I²C bus)

| Sensor | Address | Measures | Notes |
|---|---|---|---|
| Sensirion SCD30 | 0x61 | CO₂ (NDIR), temperature, humidity | Uses clock stretching, so the firmware runs the bus at 50 kHz. SEL pin left unconnected (I²C mode). Measurement interval 30 s |
| BH1750 | 0x23 | Illuminance (lux) | Domed module; it reads low and the logged values are uncorrected |

The touch controller (0x38) shares the same bus.

### SCD30 notes

- Self-heating: it reads about 1–3 °C high. Mount it 10–20 cm from the board, below or beside it. A longer measurement interval reduces the heating.
- The temperature offset is stored on the sensor and also corrects humidity. It can be set from the serial monitor; every change is logged in `events.csv`.
- Automatic self-calibration is left on. It needs about 7 days of continuous running, with fresh air at least an hour a day, to settle.

## Build settings (Arduino IDE / arduino-cli)

Board "ESP32S3 Dev Module", USB CDC On Boot: Enabled, Flash Size: 16 MB, Partition Scheme: 16M Flash (3MB APP/9.9MB FATFS), PSRAM: OPI PSRAM. ESP32 Arduino core 3.3.x (tested with 3.3.12). See [FLASHING.md](../FLASHING.md).

The display needs Freenove's TFT_eSPI fork (v2.5.43 with the ST77922 driver and `ST77922_Touch`) and their TJpg_Decoder, from the FNK0104N folder of the [Freenove ESP32-S3 Display repository](https://github.com/Freenove/Freenove_ESP32_S3_Display). Stock TFT_eSPI does not support the ST77922.
