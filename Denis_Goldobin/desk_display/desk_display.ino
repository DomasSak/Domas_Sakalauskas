// Desk display: CO2 / temperature / humidity / light, GIFs from the SD
// card's /media folder, game stats from the PC and today's weather.
// - Themed layout (default): the GIF top-left, the air card top-right and a
//   strip below: game stats (FPS, 1% / 0.1% lows, session, mouse battery)
//   while a game runs (tools/auto_brightness.py on the PC), otherwise today's
//   hourly weather from Windguru (WiFi, settings in /config.txt on the SD).
//   Themes: Death Stranding, Disco Elysium, Nothing (see theme_*.h).
// - Full-screen mode: GIFs stretched to fill 480x320; /media/full/<same name>
//   is used instead if it exists. JPEGs always fill the screen.
// - Touch: tap the GIF = next file; tap the air card (top right) = next
//   theme; tap the weather strip = next hours / whole day; hold the GIF
//   = full screen, hold anywhere in full screen = back.
// - BOOT button: short press = screen off / on (everything keeps running;
//   a tap also wakes it); hold 1 s = next theme.
// Board: esp32:esp32:esp32s3, PSRAM=opi, FlashSize=16M, CDCOnBoot=cdc,
// Partition scheme "16M Flash (3MB APP/9.9MB FATFS)".
// Display rules (verified): every Fill_Colors window is 4-px aligned in
// x, y, w and h; pixel buffers are big-endian RGB565.
// Arduino IDE settings this sketch needs (Tools menu); checked here so a wrong
// setting gives a clear message instead of a board that silently misbehaves.
#if !ARDUINO_USB_CDC_ON_BOOT
#error "Set Tools > USB CDC On Boot > Enabled (the Serial Monitor and the PC link use the USB-C port)"
#endif
#ifndef BOARD_HAS_PSRAM
#error "Set Tools > PSRAM > OPI PSRAM (GIFs, sprites and backgrounds live in PSRAM)"
#endif
#include <TFT_eSPI.h>
#include <ST77922_Touch.h>
#include <TJpg_Decoder.h>
#include <AnimatedGIF.h>
#include <FS.h>
#include <SD_MMC.h>
#include <Wire.h>
#include <SensirionI2cScd30.h>
#include <BH1750.h>
#include <vector>
#include <esp_cache.h>
#include <Preferences.h>

// SD card (Freenove FNK0104N pin map)
constexpr int SD_CMD = 4, SD_CLK = 5, SD_D0 = 6, SD_D1 = 7, SD_D2 = 2, SD_D3 = 3;
constexpr const char *MEDIA_DIR = "/media";
constexpr const char *FULL_DIR = "/media/full";
constexpr size_t MAX_FILE = 6 * 1024 * 1024;
constexpr int BOOT_BTN = 0;

constexpr int SCREEN_W = 480, SCREEN_H = 320;

TFT_eSPI tftBase;
TFT_eSprite screen(&tftBase);  // full-screen frame buffer (PSRAM)
ST77922 lcd;
ST77922_TOUCH touch;  // constructor starts Wire on IO38/39

AnimatedGIF gif;
uint16_t *gifBuf = nullptr;
int gifW = 0, gifH = 0, gifX = 0, gifY = 0;
bool gifOpen = false, splitMode = false;  // splitMode = themed layout (not full screen)
bool fullMode = false;           // user's choice, toggled by double tap
uint16_t *outBufs[2] = {};       // scaled + rotated frames, panel order
uint16_t *xmap = nullptr;        // output column -> canvas column
uint32_t *yoff = nullptr;        // output row -> canvas row offset
int outW = 0, outH = 0;

// All panel writes go through lcdFill (mutex), because GIF frames are sent
// from a separate task on core 0 while the main loop decodes the next one.
SemaphoreHandle_t lcdMutex, pushReq, pushDone;
struct { int x, y, w, h; uint16_t *buf; } pending;

uint32_t totalFrames = 0;
struct { uint32_t frames, decodeMs, pushMs, wantMs, since, xposeMs, maxGap, maxTouch, maxDecode, maxWait, resets, lastErr; } perf = {};

std::vector<String> files;
int current = 0;
uint8_t *fileData = nullptr;

SensirionI2cScd30 scd30;
BH1750 bh1750(0x23);
bool haveScd30 = false, haveBh1750 = false, haveSd = false;
float co2 = NAN, tempC = NAN, rh = NAN, lux = NAN;

// ---------- display helpers ----------
// panelOrder: buf is already in the panel's portrait order (x,y,w,h too).
void lcdFill(int x, int y, int w, int h, uint16_t *buf, bool panelOrder = false) {
  // The SPI DMA reads PSRAM directly, bypassing the CPU cache: write back any
  // dirty cache lines first, or parts of the previous frame get sent instead.
  esp_cache_msync(buf, (size_t)w * h * 2, ESP_CACHE_MSYNC_FLAG_DIR_C2M | ESP_CACHE_MSYNC_FLAG_UNALIGNED);
  xSemaphoreTake(lcdMutex, portMAX_DELAY);
  if (panelOrder) lcd.Set_Rotation(0);  // software rotation only; MADCTL is the same
  lcd.Fill_Colors(x, y, w, h, buf);
  if (panelOrder) lcd.Set_Rotation(1);
  xSemaphoreGive(lcdMutex);
}

void pushTask(void *) {
  for (;;) {
    xSemaphoreTake(pushReq, portMAX_DELAY);
    lcdFill(pending.x, pending.y, pending.w, pending.h, pending.buf, true);
    xSemaphoreGive(pushDone);
  }
}

void waitPushIdle() {  // wait until the push task has sent the last GIF frame
  xSemaphoreTake(pushDone, portMAX_DELAY);
  xSemaphoreGive(pushDone);
}

// Blue-light filter, always on, on every pixel sent to the panel (pixels are
// big-endian RGB565). Gains out of 256: day = about Windows Night light 50 %,
// night (19:00-07:00) = warmer. Switched in loop() from the clock.
uint16_t warmG = 223, warmB = 187;
static inline uint16_t warm(uint16_t be) {
  uint16_t c = be >> 8 | be << 8;
  uint16_t r = c >> 11, g = ((c >> 5) & 63) * warmG >> 8, b = (c & 31) * warmB >> 8;
  c = r << 11 | g << 5 | b;
  return c >> 8 | c << 8;
}

void pushScreen() {  // the screen sprite is redrawn before every push, so filter it in place
  uint16_t *p = (uint16_t *)screen.getPointer();
  for (int i = 0; i < SCREEN_W * SCREEN_H; i++) p[i] = warm(p[i]);
  lcdFill(0, 0, SCREEN_W, SCREEN_H, p);
}

void message(const char *line1, const char *line2 = "") {
  screen.fillSprite(TFT_BLACK);
  screen.setTextDatum(MC_DATUM);
  screen.setTextColor(TFT_WHITE);
  screen.drawString(line1, SCREEN_W / 2, SCREEN_H / 2 - 18, 4);
  screen.setTextColor(TFT_LIGHTGREY);
  screen.drawString(line2, SCREEN_W / 2, SCREEN_H / 2 + 18, 2);
  pushScreen();
}

uint16_t co2Colour(float c) {  // used by the startup message only
  if (isnan(c)) return TFT_DARKGREY;
  // German Federal Environment Agency (UBA) bands: <1000 fine, 1000-2000 air out, >2000 bad.
  if (c < 1000) return TFT_GREEN;
  if (c < 2000) return TFT_YELLOW;
  return TFT_RED;
}

// Rotate a logical w x h block into panel order (32x32 tiles, as in
// pushGifFrame) and push it; much faster than Fill_Colors' own rotation.
uint16_t *panelRot = nullptr;
void pushRotated(int x, int y, int w, int h, const uint16_t *src) {
  for (int c0 = 0; c0 < w; c0 += 32)
    for (int r0 = 0; r0 < h; r0 += 32)
      for (int c = c0; c < min(c0 + 32, w); c++) {
        uint16_t *dst = panelRot + c * h + (h - 1);
        for (int r = r0; r < min(r0 + 32, h); r++) dst[-r] = warm(src[r * w + c]);
      }
  lcdFill(LCD_WIDTH - y - h, x, h, w, panelRot, true);
}

// ---------- game FPS (sent by tools/auto_brightness.py from RTSS) ----------
// The PC sends "FPS <fps> <1% low> <0.1% low> <session s>" once a second;
// fps -1 means no game running, -1 for the others means not known (yet).
// "MOUSE <battery %> <charging 0/1>" comes every 10 s; -1 = no mouse.
constexpr int FPS_HIST = 120;  // 2 minutes
float fpsHist[FPS_HIST];
int fpsCount = 0, fpsHead = 0;
float gameFps = -1, low1 = -1, low01 = -1;
long sessionS = -1;
uint32_t fpsAt = 0;  // when the last FPS line arrived
bool fpsGame = false;
int mouseBatt = -1;
bool mouseChg = false;
uint32_t mouseAt = 0;

// CO2 history: one sample per new SCD30 reading (every 60 s), 24 h ring in PSRAM.
constexpr int SAMPLES_PER_H = 120;  // one sample per 30 s SCD30 reading
constexpr int HIST_LEN = 24 * SAMPLES_PER_H, HIST_SHOW_MIN = 6 * SAMPLES_PER_H;
float *hist = nullptr;
int histHead = 0, histCount = 0;

void pushHist(float c) {
  hist[histHead] = c;
  histHead = (histHead + 1) % HIST_LEN;
  histCount = min(histCount + 1, HIST_LEN);
}

// Readings are also appended to /log/readings.csv on the SD card (one line a
// minute: co2,temp,rh,lux, fixed width so the tail can be found by seeking).
// A "boot" line marks each restart. The last 24 h are reloaded at boot.
constexpr const char *LOG_PATH = "/log/readings.csv";
constexpr int LOG_LINE = 24;  // "%5.0f,%5.1f,%4.0f,%6.0f\n"
extern bool haveSd;

void logLine(const char *line) {
  if (!haveSd) return;
  File f = SD_MMC.open(LOG_PATH, FILE_APPEND);
  if (f) { f.print(line); f.close(); }
}

void loadHistory() {
  File f = SD_MMC.open(LOG_PATH);
  if (!f) return;
  size_t size = f.size();
  size_t start = size > (size_t)LOG_LINE * HIST_LEN ? size - (size_t)LOG_LINE * HIST_LEN : 0;
  f.seek(start - start % LOG_LINE);
  char line[LOG_LINE + 1];
  int loaded = 0;
  while (f.readBytes(line, LOG_LINE) == LOG_LINE) {
    line[LOG_LINE] = 0;
    float c = atof(line);
    if (c >= 300 && c <= 10000) { pushHist(c); loaded++; }  // skip markers and junk
  }
  Serial.printf("history: loaded %d readings from %s\n", loaded, LOG_PATH);
}

// Data log for analysis: /log/data/YYYY-MM-DD.csv, one file per local day,
// a row per SCD30 reading once the clock is set (NTP). Blank = not known.
// "gaming" is 1 while the PC reports a game; session_s is that game's session.
// The PC backs these files up with "LOGS <from date>" (see sendLogs).
constexpr const char *DATA_DIR = "/log/data";

void logData(float c) {
  if (!haveSd) return;
  time_t now = time(nullptr);
  struct tm t;
  if (now < 1700000000 || !localtime_r(&now, &t)) return;  // no clock yet
  char path[40], ts[32], luxS[12] = "", ses[12] = "", row[128];
  strftime(path, sizeof path, "/log/data/%Y-%m-%d.csv", &t);
  strftime(ts, sizeof ts, "%Y-%m-%dT%H:%M:%S%z", &t);
  if (!isnan(lux) && lux >= 0) snprintf(luxS, sizeof luxS, "%.1f", lux);
  if (fpsGame && sessionS >= 0) snprintf(ses, sizeof ses, "%ld", sessionS);
  snprintf(row, sizeof row, "%s,%ld,%.0f,%.2f,%.1f,%s,%d,%s\n", ts, (long)now, c, tempC, rh, luxS, fpsGame ? 1 : 0, ses);
  bool fresh = !SD_MMC.exists(path);
  File f = SD_MMC.open(path, FILE_APPEND);
  if (!f) return;
  if (fresh) f.print("time,unix,co2_ppm,temp_c,rh_pct,lux,gaming,session_s\n");
  f.print(row);
  f.close();
}

// "LOGS 2026-10-17" from the PC: send every data file dated that day or later,
// each as "LOGFILE <name> <bytes>", its lines prefixed "L|", "LOGEND <name>";
// then "LOGDONE".
void sendLogs(const String &line) {
  String from = line.substring(5);
  from.trim();
  Serial.setTxTimeoutMs(200);  // block while the PC reads, or lines get dropped
  std::vector<String> names;
  File dir = haveSd ? SD_MMC.open(DATA_DIR) : File();
  if (dir)
    for (File f = dir.openNextFile(); f; f = dir.openNextFile()) {
      String n = f.name();
      if (!f.isDirectory() && n.endsWith(".csv") && n >= from) names.push_back(n);
    }
  std::sort(names.begin(), names.end());
  for (auto &n : names) {
    File f = SD_MMC.open(String(DATA_DIR) + "/" + n);
    if (!f) continue;
    Serial.printf("LOGFILE %s %u\n", n.c_str(), (unsigned)f.size());
    while (f.available()) {
      String l = f.readStringUntil('\n');
      Serial.print("L|");
      Serial.println(l);
    }
    f.close();
    Serial.printf("LOGEND %s\n", n.c_str());
  }
  Serial.println("LOGDONE");
  Serial.setTxTimeoutMs(0);
}

// Events for analysis: /log/data/events.csv (boots, sensor settings, log resets),
// so steps in the data can be explained. Events before the clock is set wait in
// RAM and are written with their real time once NTP has it.
// time,unix,event,detail   (detail is quoted; it may hold commas)
struct PendingEvent { uint32_t ms; char ev[16]; char detail[96]; };
PendingEvent pendingEv[8];
int pendingN = 0;

bool clockSet() { return time(nullptr) >= 1700000000; }

void writeEvent(time_t when, const char *ev, const char *detail) {
  if (!haveSd) return;
  struct tm t;
  localtime_r(&when, &t);
  char ts[32];
  strftime(ts, sizeof ts, "%Y-%m-%dT%H:%M:%S%z", &t);
  const char *path = "/log/data/events.csv";
  bool fresh = !SD_MMC.exists(path);
  File f = SD_MMC.open(path, FILE_APPEND);
  if (!f) return;
  if (fresh) f.print("time,unix,event,detail\n");
  f.printf("%s,%ld,%s,\"%s\"\n", ts, (long)when, ev, detail);
  f.close();
}

void flushEvents() {  // called once a second-ish; writes events that waited for the clock
  if (!pendingN || !clockSet()) return;
  time_t now = time(nullptr);
  for (int i = 0; i < pendingN; i++) writeEvent(now - (time_t)((millis() - pendingEv[i].ms) / 1000), pendingEv[i].ev, pendingEv[i].detail);
  pendingN = 0;
}

void logEvent(const char *ev, const char *fmt, ...) {
  char detail[96];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(detail, sizeof detail, fmt, ap);
  va_end(ap);
  for (char *p = detail; *p; p++) if (*p == '"') *p = '\'';
  Serial.printf("event: %s %s\n", ev, detail);
  if (clockSet()) { flushEvents(); writeEvent(time(nullptr), ev, detail); return; }
  if (pendingN < 8) {
    PendingEvent &e = pendingEv[pendingN++];
    e.ms = millis();
    strlcpy(e.ev, ev, sizeof e.ev);
    strlcpy(e.detail, detail, sizeof e.detail);
  }
}

const char *resetReason();  // defined further down

// Game sessions: /log/data/play_sessions.csv, a row when a game ends, with what
// the session did to the room (CO2 / temperature at start and end).
// start_time,start_unix,end_time,end_unix,duration_s,co2_start_ppm,co2_end_ppm,temp_start_c,temp_end_c
void trackSession() {
  static bool was = false;
  static time_t start = 0;
  static float c0 = NAN, t0 = NAN;
  static long lastS = 0;
  if (fpsGame && sessionS >= 0) lastS = sessionS;
  if (fpsGame == was) return;
  was = fpsGame;
  time_t now = time(nullptr);
  if (fpsGame) {  // started (the PC may already have been counting)
    start = now - max(0L, sessionS);
    c0 = co2; t0 = tempC; lastS = max(0L, sessionS);
    return;
  }
  if (!haveSd || !clockSet() || start < 1700000000) return;
  long dur = max(lastS, (long)(now - start));
  if (dur < 60) return;  // a blip, not a session
  char a[32], b[32];
  struct tm t;
  localtime_r(&start, &t); strftime(a, sizeof a, "%Y-%m-%dT%H:%M:%S%z", &t);
  localtime_r(&now, &t); strftime(b, sizeof b, "%Y-%m-%dT%H:%M:%S%z", &t);
  const char *path = "/log/data/play_sessions.csv";
  bool fresh = !SD_MMC.exists(path);
  File f = SD_MMC.open(path, FILE_APPEND);
  if (!f) return;
  if (fresh) f.print("start_time,start_unix,end_time,end_unix,duration_s,co2_start_ppm,co2_end_ppm,temp_start_c,temp_end_c\n");
  auto num = [](float v, const char *fm, char *o) { if (isnan(v)) o[0] = 0; else snprintf(o, 12, fm, v); return o; };
  char s1[12], s2[12], s3[12], s4[12];
  f.printf("%s,%ld,%s,%ld,%ld,%s,%s,%s,%s\n", a, (long)start, b, (long)now, dur,
           num(c0, "%.0f", s1), num(co2, "%.0f", s2), num(t0, "%.2f", s3), num(tempC, "%.2f", s4));
  f.close();
  Serial.printf("session logged: %ld s\n", dur);
}
void addHistory(float c) {
  if (!hist || c < 300 || c > 10000) return;  // a bad reading would wreck the graph scale
  pushHist(c);
  char line[LOG_LINE + 1];
  snprintf(line, sizeof line, "%5.0f,%5.1f,%4.0f,%6.0f\n", c, tempC, rh, isnan(lux) ? -1.0f : lux);
  logLine(line);
  logData(c);
}

// ---------- backlight ----------
// Backlight is IO41 (driven as a plain GPIO by Freenove's driver); take it
// over with PWM. Auto mode follows lux on a log curve, faded smoothly.
constexpr int BL_PIN = 41;
constexpr uint32_t BL_FREQ = 20000;  // above hearing, no visible flicker
constexpr uint8_t BL_BITS = 10;
float blLevel = 1.0, blTarget = 1.0;  // 0..1
int blManual = -1;                    // -1 = auto, else 0..100 %
bool screenOff = false;               // BOOT button: backlight off, everything else runs

void writeBacklight() {
  // Perceived brightness is roughly quadratic in duty, so square it.
  ledcWrite(BL_PIN, screenOff ? 0 : (uint32_t)(blLevel * blLevel * ((1 << BL_BITS) - 1)));
}

void setScreenOff(bool off) {
  screenOff = off;
  writeBacklight();  // at once, no fade: it's a button
  Serial.printf("screen %s\n", off ? "off" : "on");
}

void initBacklight() {
  ledcAttach(BL_PIN, BL_FREQ, BL_BITS);
  ledcWrite(BL_PIN, (1 << BL_BITS) - 1);
}

void updateBacklightTarget() {
  if (blManual >= 0) { blTarget = blManual / 100.0f; return; }
  if (isnan(lux)) return;
  // 0 lux -> 15 %, ~20 lux (lit room, domed sensor) -> 50 %, >= 1000 lux -> 100 %
  blTarget = constrain(0.15f + 0.28f * log10f(1.0f + lux), 0.15f, 1.0f);
}

void stepBacklight() {
  static uint32_t last = 0;
  if (millis() - last < 30) return;
  last = millis();
  float d = blTarget - blLevel;
  if (fabsf(d) < 0.002f) return;
  blLevel += constrain(d, -0.01f, 0.01f);  // about 3 s for a full sweep (keeps following lux while off)
  writeBacklight();
}

// ---------- sensors ----------
void initSensors() {
  Wire.setClock(50000);  // SCD30 clock-stretches; touch is fine at this speed
  Wire.setTimeOut(200);
  scd30.begin(Wire, SCD30_I2C_ADDR_61);
  uint8_t ma, mi;
  haveScd30 = scd30.readFirmwareVersion(ma, mi) == 0;
  if (haveScd30) scd30.startPeriodicMeasurement(0);
  haveBh1750 = bh1750.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, 0x23, &Wire);
  Serial.printf("SCD30 %s, BH1750 %s\n", haveScd30 ? "ok" : "missing", haveBh1750 ? "ok" : "missing");
}

void airingUpdate(float c, float t, float h);  // airing.h

void readSensors() {
  if (haveScd30) {
    uint16_t ready = 0;
    float c, t, h;
    if (scd30.getDataReady(ready) == 0 && ready && scd30.readMeasurementData(c, t, h) == 0 && c > 0) {
      // Shown CO2 = mean of the last 4 readings (2 min); history keeps every raw one.
      static float last4[4]; static int n4 = 0;
      last4[n4 % 4] = c; n4++;
      float s = 0; int k = min(n4, 4);
      for (int i = 0; i < k; i++) s += last4[i];
      co2 = s / k; tempC = t; rh = h;
      // The SCD30 sometimes flags the same measurement ready twice in a row (seen
      // right after boot); keep it out of the history and the data log.
      static float pc = NAN, pt = NAN, ph = NAN;
      static uint32_t pms = 0;
      bool dup = c == pc && t == pt && h == ph && millis() - pms < 5000;
      pc = c; pt = t; ph = h; pms = millis();
      if (!dup) { addHistory(c); airingUpdate(c, t, h); }
    }
  }
  if (haveBh1750) lux = bh1750.readLightLevel();
}

// ---------- themed UI ----------
#include "fonts.h"
#include "icons.h"
#include "config.h"
#include "net.h"
#include "ui.h"
#include "airing.h"
#include "playweek.h"
#include "theme_v3.h"
#include "themes.h"

// ---------- SD card ----------
bool hasExt(const String &n, const char *ext) {
  String l = n; l.toLowerCase();
  return l.endsWith(ext);
}

void scanMedia() {
  files.clear();
  File dir = SD_MMC.open(MEDIA_DIR);
  if (!dir || !dir.isDirectory()) return;
  for (File f = dir.openNextFile(); f; f = dir.openNextFile()) {
    String n = f.name();
    if (f.isDirectory() || n.startsWith(".")) continue;  // skip macOS "._" files too
    if (hasExt(n, ".gif")) {
      // Logical screen size sits at bytes 6..9; AnimatedGIF can't do > 480 wide.
      uint8_t h[10] = {0};
      f.read(h, sizeof h);
      int w = h[6] | h[7] << 8, ht = h[8] | h[9] << 8;
      if (w > SCREEN_W || ht > SCREEN_H) {
        Serial.printf("skip %s: %dx%d is larger than 480x320\n", n.c_str(), w, ht);
        continue;
      }
    } else if (!hasExt(n, ".jpg") && !hasExt(n, ".jpeg")) {
      continue;
    }
    files.push_back(String(MEDIA_DIR) + "/" + n);
  }
  std::sort(files.begin(), files.end(), [](const String &a, const String &b) { return a < b; });
}

size_t loadFile(const String &path) {
  free(fileData);
  fileData = nullptr;
  File f = SD_MMC.open(path);
  if (!f) return 0;
  size_t n = f.size();
  Serial.printf("  %u bytes\n", (unsigned)n);
  if (n == 0 || n > MAX_FILE || !(fileData = (uint8_t *)ps_malloc(n))) return 0;
  size_t got = f.read(fileData, n);
  return got == n ? n : 0;
}

// ---------- JPEG ----------
bool jpgToSprite(int16_t x, int16_t y, uint16_t w, uint16_t h, uint16_t *bmp) {
  if (y >= SCREEN_H) return false;
  screen.pushImage(x, y, w, h, bmp);
  return true;
}

bool showJpg(size_t len) {
  uint16_t w = 0, h = 0;
  if (TJpgDec.getJpgSize(&w, &h, fileData, len) != JDR_OK) return false;
  uint8_t scale = 1;
  while (scale < 8 && (w / scale > SCREEN_W || h / scale > SCREEN_H)) scale *= 2;
  TJpgDec.setJpgScale(scale);
  screen.fillSprite(TFT_BLACK);
  bool ok = TJpgDec.drawJpg((SCREEN_W - w / scale) / 2, (SCREEN_H - h / scale) / 2, fileData, len) == JDR_OK;
  pushScreen();
  Serial.printf("  JPEG %ux%u, scale 1/%u%s\n", w, h, scale, ok ? "" : " (decode error)");
  return ok;
}

// ---------- GIF ----------
// Turbo mode only calls back in COOKED mode, with pPixels replaced by a
// pre-converted line that is wrong for transparent pixels. So in turbo mode
// read the raw palette indices from the turbo buffer instead: the frame is
// decoded there row by row (in file order, hence the counter, which loop()
// resets before each frame) before any callback happens.
bool gifTurbo = false, useTurbo = false;  // turbo measured no faster here
int gifRawRow = 0;

void gifDraw(GIFDRAW *d) {
  uint8_t *s = gifTurbo ? gif.getTurboBuf() + (gifRawRow++) * d->iWidth : d->pPixels;
  int y = d->iY + d->y;
  if (y >= gifH) return;
  int w = min(d->iWidth, gifW - d->iX);
  uint16_t *dst = gifBuf + y * gifW + d->iX;
  if (gifTurbo && (!d->ucHasTransparency || d->ucDisposalMethod == 2)) {
    memcpy(dst, d->pPixels, w * 2);  // the library's cooked line is right here
    return;
  }
  uint16_t *pal = d->pPalette;
  if (d->ucDisposalMethod == 2)
    for (int x = 0; x < w; x++)
      if (s[x] == d->ucTransparent) s[x] = d->ucBackground;
  if (d->ucHasTransparency) {
    for (int x = 0; x < w; x++)
      if (s[x] != d->ucTransparent) dst[x] = pal[s[x]];
  } else {
    for (int x = 0; x < w; x++) dst[x] = pal[s[x]];
  }
}

void closeGif() {
  waitPushIdle();  // the push task may still be reading an output buffer
  if (gifOpen) {
    gif.freeTurboBuf([](void *p) { free(p); });
    gif.freeFrameBuf([](void *p) { free(p); });
    gif.close();
  }
  gifOpen = false;
  free(gifBuf); gifBuf = nullptr;
  free(outBufs[0]); outBufs[0] = nullptr;
  free(outBufs[1]); outBufs[1] = nullptr;
  free(xmap); xmap = nullptr;
  free(yoff); yoff = nullptr;
}

// Scale and rotate the canvas into panel (portrait) order in one pass, then
// hand it to the push task on core 0, so the SPI transfer of this frame
// overlaps decoding the next one. Letting Fill_Colors rotate instead costs a
// malloc plus a column-order transpose through PSRAM every frame (up to
// 135 ms for 408x320); 32x32 tiles keep both sides in cache.
// Landscape (rotation 1) maps logical (col,row) to panel x = 319-row, y = col.
void pushGifFrame() {
  static int idx = 0;
  uint16_t *out = outBufs[idx];  // the other buffer may still be in flight
  const int pw = outH;           // panel-space width of this window
  uint32_t tx0 = millis();
  for (int c0 = 0; c0 < outW; c0 += 32) {
    int c1 = min(c0 + 32, outW);
    for (int r0 = 0; r0 < outH; r0 += 32) {
      int r1 = min(r0 + 32, outH);
      for (int c = c0; c < c1; c++) {
        const uint16_t *srcCol = gifBuf + xmap[c];
        uint16_t *dst = out + c * pw + (pw - 1);
        for (int r = r0; r < r1; r++) dst[-r] = warm(srcCol[yoff[r]]);
      }
    }
  }
  perf.xposeMs += millis() - tx0;
  uint32_t tw = millis();
  xSemaphoreTake(pushDone, portMAX_DELAY);  // previous frame finished sending
  perf.maxWait = max(perf.maxWait, millis() - tw);
  pending = {LCD_WIDTH - gifY - outH, gifX, outH, outW, out};
  xSemaphoreGive(pushReq);
  idx ^= 1;
}

// Debug: 'd' over serial dumps the last frame sent to the panel (panel order,
// big-endian RGB565) as hex rows, so it can be checked on the PC.
void dumpLastFrame() {
  if (!gifOpen) return;
  waitPushIdle();
  const uint8_t *p = (const uint8_t *)pending.buf;
  Serial.printf("DUMP %d %d\n", pending.w, pending.h);
  for (int y = 0; y < pending.h; y++) {
    for (int i = 0; i < pending.w * 2; i++) Serial.printf("%02x", p[y * pending.w * 2 + i]);
    Serial.println();
  }
  Serial.println("END");
}

bool openGif(size_t len) {
  if (!gif.open(fileData, len, gifDraw)) {
    Serial.printf("  GIF open failed (error %d, %u bytes)\n", gif.getLastError(), (unsigned)len);
    return false;
  }
  gifOpen = true;
  // Turbo mode (~2x faster decode): needs a turbo buffer (~48 KB + canvas,
  // internal RAM if it fits), an 8-bit frame buffer and COOKED draw type,
  // otherwise the library never calls gifDraw. See gifDraw for how the raw
  // pixels are read back.
  gifTurbo = useTurbo &&
      (gif.allocTurboBuf([](uint32_t n) -> void * { return heap_caps_malloc(n, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT); }) == GIF_SUCCESS ||
       gif.allocTurboBuf([](uint32_t n) -> void * { return ps_malloc(n); }) == GIF_SUCCESS) &&
      gif.allocFrameBuf([](uint32_t n) -> void * { return ps_malloc(n); }) == GIF_SUCCESS;
  if (gifTurbo) {
    gif.setDrawType(GIF_DRAW_COOKED);
  } else {
    gif.freeTurboBuf([](void *p) { free(p); });
    gif.freeFrameBuf([](void *p) { free(p); });
    gif.setDrawType(GIF_DRAW_RAW);
    Serial.println("  (no memory for turbo mode)");
  }
  int cw = gif.getCanvasWidth(), ch = gif.getCanvasHeight();
  gifW = (cw + 3) & ~3;  // pad to the panel's 4-px alignment
  gifH = (ch + 3) & ~3;
  if (gifW > SCREEN_W || gifH > SCREEN_H) {
    Serial.printf("  GIF %dx%d is larger than 480x320, skipping\n", cw, ch);
    return false;
  }
  if (!(gifBuf = (uint16_t *)ps_calloc(gifW * gifH, sizeof(uint16_t)))) {
    Serial.println("  out of PSRAM for GIF canvas");
    return false;
  }
  splitMode = !fullMode;
  // Themed: fit the GIF box (up to 2x up, nearest neighbour), centred.
  // Full screen: stretch to fit 480x320. Sizes rounded down to 4 px.
  int boxW = splitMode ? GIF_BW : SCREEN_W, boxH = splitMode ? GIF_BH : SCREEN_H;
  float s = min((float)boxW / cw, (float)boxH / ch);
  if (splitMode) s = min(s, 2.0f);
  outW = max(4, min((int)(cw * s), boxW) & ~3);
  outH = max(4, min((int)(ch * s), boxH) & ~3);
  if (splitMode) {  // equal borders: the space left in the box must split into 4-px-aligned halves on both sides
    float aspect = (float)cw / ch;
    int bestW = outW, bestH = outH; long best = -1;
    for (int h = boxH; h >= boxH - 64 && h >= 8; h -= 8)
      for (int w = boxW; w >= boxW - 64 && w >= 8; w -= 8) {
        float err = fabsf((float)w / h / aspect - 1);
        if (w > cw * 2 || h > ch * 2 || err > .04f) continue;
        if ((long)w * h > best) { best = (long)w * h; bestW = w; bestH = h; }
      }
    if (best > 0) { outW = bestW; outH = bestH; }
  }
  bool stretched = outW != gifW || outH != gifH;
  gifX = (splitMode ? GIF_BX : 0) + (((boxW - outW) / 2) & ~3);
  gifY = (splitMode ? GIF_BY : 0) + (((boxH - outH) / 2) & ~3);
  int srcW = stretched ? cw : outW, srcH = stretched ? ch : outH;
  for (auto &b : outBufs) b = (uint16_t *)ps_malloc(outW * outH * sizeof(uint16_t));
  xmap = (uint16_t *)malloc(outW * sizeof(uint16_t));
  yoff = (uint32_t *)malloc(outH * sizeof(uint32_t));
  if (!outBufs[0] || !outBufs[1] || !xmap || !yoff) {
    Serial.println("  out of memory for GIF output");
    return false;
  }
  for (int x = 0; x < outW; x++) xmap[x] = x * srcW / outW;
  for (int y = 0; y < outH; y++) yoff[y] = (y * srcH / outH) * gifW;
  if (splitMode) drawLayout();
  else { screen.fillSprite(TFT_BLACK); pushScreen(); }
  Serial.printf("  GIF %dx%d -> %dx%d, %s\n", cw, ch, outW, outH, splitMode ? THEMES[themeIdx].name : "full screen");
  return true;
}

// ---------- PC link ----------
void onFpsLine(const String &line) {  // "FPS 143.5 98.2 71.0 3725"
  float f[4] = {-1, -1, -1, -1};  // fps, 1% low, 0.1% low, session s; missing fields stay -1
  const char *p = line.c_str() + 4;
  for (int i = 0; i < 4; i++) {
    char *end;
    float x = strtof(p, &end);
    if (end == p) break;
    f[i] = x; p = end;
  }
  fpsAt = millis();
  bool wasGame = fpsGame;
  fpsGame = f[0] >= 0;
  if (fpsGame) {
    gameFps = f[0]; low1 = f[1]; low01 = f[2]; sessionS = (long)f[3];
    sessFps(f[0], f[1]);
    fpsHist[fpsHead] = f[0];
    fpsHead = (fpsHead + 1) % FPS_HIST;
    fpsCount = min(fpsCount + 1, FPS_HIST);
  } else if (wasGame) {
    fpsCount = fpsHead = 0;  // new game, new graph
  }
  if (fpsGame != wasGame) drawLayout();  // game started / ended: other background and strip
  // (while a game runs the strip redraws once a second from loop(), see sessionNow)
}

void onMouseLine(const String &line) {  // "MOUSE 87 0"
  int b = -1, chg = 0;
  sscanf(line.c_str() + 6, "%d %d", &b, &chg);
  mouseBatt = b; mouseChg = chg; mouseAt = millis();
}

// ---------- playlist ----------
// Show files[current + step], skipping files that fail; step 0 = reload current.
void showFile(int step) {
  closeGif();
  if (files.empty()) {
    message(haveSd ? "No files in /media" : "No SD card", "Add .gif / .jpg files to /media and reset");  // (themes need a GIF)
    return;
  }
  int n = files.size();
  for (int tries = 0; tries < n; tries++) {
    current = ((current + step) % n + n) % n;
    step = step ? step : 1;  // if the current file fails, move on
    String path = files[current];
    if (fullMode) {
      String alt = String(FULL_DIR) + path.substring(path.lastIndexOf('/'));
      if (SD_MMC.exists(alt)) path = alt;
    }
    Serial.printf("[%d/%d] %s\n", current + 1, n, path.c_str());
    size_t len = loadFile(path);
    if (!len) { Serial.println("  could not load (missing, empty, or > 6 MB)"); continue; }
    bool ok = hasExt(path, ".gif") ? openGif(len) : showJpg(len);
    if (ok) return;
    closeGif();
  }
  message("Couldn't show any file", "Check the serial log for details");
}

// True once per finger press (on touch-down). The controller also sends a
// report when the finger lifts, with no valid point: Get_Touch() then returns
// true but leaves the coordinates untouched, so zero them first to tell the
// two apart. A press also ends after 300 ms without reports.
int tapX = -1, tapY = -1;  // where the last touch started (landscape 480x320)
constexpr uint32_t HOLD_MS = 700;

// Touch gestures: 0 = nothing, 1 = tap (on release, shorter than HOLD_MS),
// 2 = hold (fires once at HOLD_MS while the finger is still down).
// The controller also sends a report when the finger lifts, with no valid
// point: Get_Touch() then returns true but leaves the coordinates untouched,
// so zero them first to tell the two apart. A press also ends after 300 ms
// without reports.
int touchEvent() {
  static uint32_t lastPoll = 0, lastValid = 0, pressStart = 0;
  static bool down = false, held = false;
  if (millis() - lastPoll < 15) return 0;  // don't flood the shared I2C bus
  lastPoll = millis();
  touch.touch.x[0] = touch.touch.y[0] = 0;
  uint32_t t0 = millis();
  bool report = touch.Get_Touch();
  perf.maxTouch = max(perf.maxTouch, millis() - t0);
  bool valid = report && (touch.touch.x[0] || touch.touch.y[0]);
  if (valid) {
    lastValid = millis();
    if (!down) {
      down = true; held = false; pressStart = millis();
      tapX = touch.touch.x[0]; tapY = touch.touch.y[0];
      Serial.printf("touch at %d,%d\n", tapX, tapY);
    } else if (!held && millis() - pressStart >= HOLD_MS) {
      held = true;
      return 2;
    }
    return 0;
  }
  if (down && ((report && !valid) || millis() - lastValid > 300)) {
    down = false;
    if (!held) return 1;
  }
  return 0;
}

const char *resetReason() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "power on";
    case ESP_RST_SW: return "software restart";
    case ESP_RST_PANIC: return "CRASH (panic)";
    case ESP_RST_INT_WDT: return "CRASH (interrupt watchdog)";
    case ESP_RST_TASK_WDT: return "CRASH (task watchdog)";
    case ESP_RST_WDT: return "CRASH (other watchdog)";
    case ESP_RST_BROWNOUT: return "BROWNOUT (supply voltage dipped)";
    case ESP_RST_USB: return "USB reset";
    default: return "other";
  }
}

void setup() {
  Serial.setRxBufferSize(32768);  // room for SD uploads from the PC ('U')
  Serial.begin(115200);
  // With nobody reading the USB port (PC off, charger, port closed) every print
  // would block until a timeout, slowing the GIF to a crawl. Drop output instead.
  Serial.setTxTimeoutMs(0);
  delay(1500);  // give the PC a moment to reopen the port so this line isn't lost
  Serial.printf("\n=== boot, reset reason: %s ===\n", resetReason());
  lcd.Init();
  lcd.Set_Rotation(1);  // landscape 480x320
  lcdMutex = xSemaphoreCreateMutex();
  pushReq = xSemaphoreCreateBinary();
  pushDone = xSemaphoreCreateBinary();
  xSemaphoreGive(pushDone);
  xTaskCreatePinnedToCore(pushTask, "lcdPush", 4096, nullptr, 2, nullptr, 0);
  initBacklight();
  screen.setColorDepth(16);
  screen.createSprite(SCREEN_W, SCREEN_H);
  screen.setSwapBytes(true);
  panelRot = (uint16_t *)ps_malloc(SCREEN_W * 136 * sizeof(uint16_t));  // biggest panel push: the 480x136 strip
  hist = (float *)ps_malloc(HIST_LEN * sizeof(float));
  message("Starting...");

  pinMode(BOOT_BTN, INPUT_PULLUP);
  touch.init();
  touch.Set_Rotation(1);
  initSensors();

  SD_MMC.setPins(SD_CLK, SD_CMD, SD_D0, SD_D1, SD_D2, SD_D3);
  haveSd = SD_MMC.begin("/sdcard", false);  // 4-bit mode
  if (haveSd) {
    Serial.printf("SD card: %llu MB\n", SD_MMC.cardSize() / (1024 * 1024));
    scanMedia();
    SD_MMC.mkdir("/log");
    SD_MMC.mkdir(DATA_DIR);
    loadHistory();
    logLine("boot ,     ,    ,      \n");
    loadConfig();
  } else {
    Serial.println("SD card not found");
  }
  startNet();
  initThemes();
  playLoad();
  ledOff();
  logEvent("boot", "reset %s; firmware %s %s; scd30 %s; bh1750 %s; sd %s", resetReason(), __DATE__, __TIME__,
           haveScd30 ? "ok" : "missing", haveBh1750 ? "ok" : "missing", haveSd ? "ok" : "missing");
  Serial.printf("%u media file(s) in %s\n", (unsigned)files.size(), MEDIA_DIR);

  TJpgDec.setCallback(jpgToSprite);
  gif.begin(GIF_PALETTE_RGB565_BE);
  if (!files.empty()) current = esp_random() % files.size();  // a random file after every reset
  showFile(0);
}

// BOOT button (IO0, active low): short press = screen off / on (on release);
// hold 1 s = next theme.
void handleBoot() {
  static bool down = false, longDone = false;
  static uint32_t t0 = 0, lastChange = 0;
  bool now = digitalRead(BOOT_BTN) == LOW;
  if (now != down && millis() - lastChange > 30) {  // debounce
    lastChange = millis();
    down = now;
    if (down) { t0 = millis(); longDone = false; }
    else if (!longDone) setScreenOff(!screenOff);
  }
  if (down && !longDone && millis() - t0 >= 1000) {
    longDone = true;
    if (screenOff) setScreenOff(false);
    nextTheme();
  }
}

// Tap: GIF = next file, air card = next theme, weather strip = next hours /
// whole day. Hold the GIF = full screen; hold anywhere in full screen = back.
// Returns true if the GIF changed.
bool handleTouch() {
  handleBoot();
  int ev = touchEvent();
  if (!ev) return false;
  if (screenOff) { setScreenOff(false); return false; }  // a touch on a dark screen only wakes it
  bool onAir = themed() && tapX >= AIR_X && tapY < AIR_H;
  bool onStrip = themed() && tapY >= STRIP_Y;
  bool onGif = fullMode || (themed() && tapX < AIR_X && tapY < AIR_H);  // the picture box (or all of it in full screen)
  if (ev == 2) {
    if (onGif) {
      fullMode = !fullMode;
      Serial.printf("hold: %s mode\n", fullMode ? "full screen" : "themed");
      showFile(0);
      return true;
    }
    return false;
  }
  if (onAir) { nextTheme(); return false; }
  if (onStrip && reportShowing()) { reportAt = 0; drawStrip(); return false; }  // tap closes the session card
  if (onStrip && !fpsGame) { wxView = (wxView + 1) % 3; wxViewAt = millis(); drawStrip(); return false; }  // hours -> days -> today
  if (onGif && files.size() > 1) { showFile(1); return true; }
  return false;
}

// The session card as a 24-bit BMP: /log/sessions/YYYY-MM-DD_HHMM.bmp (the strip sprite, 480x136).
void saveReportBmp() {
  reportSavePending = false;
  if (!haveSd || !report.end) return;
  struct tm t;
  localtime_r(&report.end, &t);
  char path[48];
  strftime(path, sizeof path, "/log/sessions/%Y-%m-%d_%H%M.bmp", &t);
  SD_MMC.mkdir("/log/sessions");
  File f = SD_MMC.open(path, FILE_WRITE);
  if (!f) return;
  const int w = stripSpr.width(), h = stripSpr.height();
  const uint32_t row = (w * 3 + 3) & ~3u;
  uint8_t hd[54] = {'B', 'M'};
  auto put32 = [&](int o, uint32_t v) { hd[o] = v; hd[o + 1] = v >> 8; hd[o + 2] = v >> 16; hd[o + 3] = v >> 24; };
  put32(2, 54 + row * h); put32(10, 54); put32(14, 40); put32(18, w); put32(22, h);
  hd[26] = 1; hd[28] = 24; put32(34, row * h);
  f.write(hd, sizeof hd);
  const uint8_t *p = (const uint8_t *)stripSpr.getPointer();  // big-endian RGB565
  std::vector<uint8_t> line(row, 0);
  for (int y = h - 1; y >= 0; y--) {  // BMP rows go bottom-up, pixels as B, G, R
    for (int x = 0; x < w; x++) {
      uint16_t v = p[(y * w + x) * 2] << 8 | p[(y * w + x) * 2 + 1];
      line[x * 3] = (v & 31) << 3; line[x * 3 + 1] = ((v >> 5) & 63) << 2; line[x * 3 + 2] = (v >> 11) << 3;
    }
    f.write(line.data(), row);
  }
  f.close();
  Serial.printf("session card saved: %s\n", path);
}

void loop() {
  static uint32_t lastSensor = 0;

  if (Serial.available() && (Serial.peek() == 'F' || Serial.peek() == 'M' || Serial.peek() == 'L')) {  // "FPS ..." / "MOUSE ..." / "LOGS ..." line from the PC
    String line = Serial.readStringUntil('\n');
    if (line.startsWith("FPS ")) onFpsLine(line);
    if (line.startsWith("MOUSE ")) onMouseLine(line);
    if (line.startsWith("LOGS ")) sendLogs(line);
  } else if (Serial.available()) {
    char c = Serial.read();
    bool bang = c == '!';  // sensor-changing commands must be sent as "!c420", "!o60", ...
    if (bang) c = Serial.read();
    auto danger = [&](char k) { return c == k && bang; };
    if (c == 'n') showFile(1);
    if (c == 't') { useTurbo = !useTurbo; Serial.printf("turbo %s\n", useTurbo ? "on" : "off"); showFile(0); }
    if (c == 'd') dumpLastFrame();
    if (c == 'p' || c == 'q' || c == 'g') {  // debug: dump the air card / strip sprite (logical order) as hex rows
      Serial.setTxTimeoutMs(200);  // block while the PC reads, or rows get dropped
      TFT_eSprite &sp = c == 'p' ? airSpr : c == 'q' ? stripSpr : bandSpr;
      const uint8_t *p = (const uint8_t *)sp.getPointer();
      Serial.printf("DUMP %d %d\n", sp.width(), sp.height());
      for (int y = 0; y < sp.height(); y++) {
        for (int i = 0; i < sp.width() * 2; i++) Serial.printf("%02x", p[y * sp.width() * 2 + i]);
        Serial.println();
      }
      Serial.println("END");
      Serial.setTxTimeoutMs(0);
    }
    if (danger('X')) {  // clear the graph history and start a fresh log file
      histCount = histHead = 0;
      bool ok = SD_MMC.remove(LOG_PATH);
      Serial.printf("history cleared, log file %s\n", ok ? "deleted" : "not found");
      logEvent("history_cleared", "graph history and readings.csv cleared (daily data files kept)");
      drawAir();
    }
    if (c == 'a') {  // debug: preview the airing line (open -> fresh -> cold -> aired -> off)
      static int k = 0;
      k = (k + 1) % 5;
      airState = Airing{};
      if (k) { airState.open = true; airState.startMs = millis() - 6 * 60000; airState.c0 = airAt(0).c + 870; airState.cue = (AirCue)(k - 1); airState.cueMs = millis(); }
      drawAir();
    }
    if (c == 'j' && !fpsGame) {  // debug: preview the session card with made-up numbers (not saved)
      report = SessReport{};
      report.dur = 5520; report.start = time(nullptr) - 5520; report.end = time(nullptr);
      report.fpsAvg = 138.6f; report.low1Avg = 96.2f; report.fpsMin = 41; report.dips = 3;
      report.co2a = 820; report.co2b = 1232; report.ta = 22.6f; report.tb = 24.0f;
      reportAt = millis();
    }
    if (c == 'y') {  // debug: made-up week of play time for previews (never saved; reset to undo)
      const uint16_t demo[7] = {45, 0, 130, 210, 20, 0, 95};
      memcpy(playWeek.min, demo, sizeof demo); playWeek.day = localDay(); playDemo = true; drawStrip();
    }
    if (c == 'h') {  // debug: fill 6 h of made-up CO2 history to preview the graph
      for (int i = 0; i < HIST_SHOW_MIN; i++) pushHist(700 + 500 * sinf(i / 40.0f) + i);  // not logged to SD
      drawAir();
    }
    if (danger('o') && haveScd30) {  // "o60" = temperature offset 0.60 C (stored on the sensor)
      int v = Serial.parseInt();
      int16_t err = scd30.setTemperatureOffset(constrain(v, 0, 1000));
      delay(100);
      uint16_t now = 0;
      scd30.getTemperatureOffset(now);
      Serial.printf("SCD30 temperature offset set (err %d): %.2f C\n", err, now / 100.0);
      logEvent("temp_offset", "%.2f C (err %d)", now / 100.0, err);
    }
    if (danger('c') && haveScd30) {  // "c420" = forced recalibration to 420 ppm (sensor in fresh air)
      int ppm = Serial.parseInt();
      int16_t err = scd30.forceRecalibration(constrain(ppm, 400, 2000));
      delay(100);
      uint16_t ref = 0;
      scd30.getForceRecalibrationStatus(ref);
      Serial.printf("SCD30 forced recalibration (err %d): reference %u ppm\n", err, ref);
      logEvent("frc", "forced recalibration to %u ppm (err %d)", ref, err);
    }
    if (danger('m') && haveScd30) {  // "m60" = SCD30 measurement interval 60 s (stored on the sensor)
      int s = Serial.parseInt();  // not inside constrain(): it's a macro and would read twice
      s = constrain(s, 2, 1800);
      int16_t err = scd30.setMeasurementInterval(s);
      delay(100);  // SCD30 needs a moment before the read-back reflects it
      uint16_t v = 0;
      scd30.getMeasurementInterval(v);
      Serial.printf("SCD30 interval %d s requested (err %d): sensor reports %u s\n", s, err, v);
      logEvent("interval", "measurement interval %u s (err %d)", v, err);
    }
    if (c == 'f') { fullMode = !fullMode; showFile(0); }
    if (c == 'T') nextTheme();
    if (c == 'V') { wxView = (wxView + 1) % 3; wxViewAt = millis(); drawStrip(); }  // next weather view
    if (c == 'W') {  // debug: sample weather (for previews without WiFi)
      Wx w;
      const int8_t tp[16] = {6, 7, 8, 10, 12, 13, 14, 14, 13, 12, 11, 10, 9, 9, 8, 8};
      const uint8_t cl[16] = {90, 80, 60, 40, 25, 20, 30, 45, 60, 75, 90, 100, 100, 95, 85, 10};
      const float rn[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, .2f, .9f, 1.8f, 2.3f, 1.1f, .3f, 0};
      w.n = 16;
      for (int i = 0; i < 16; i++) { w.hour[i] = 7 + i; w.temp[i] = tp[i]; w.cloud[i] = cl[i]; w.rain[i] = rn[i]; w.night[i] = 7 + i < 8 || 7 + i >= 19; w.hwind[i] = 15 + (i >= 9 && i <= 11) * 15; w.hgust[i] = i == 10 ? 64 : i == 9 || i == 11 ? 46 : 24; }
      w.nn = 6;
      const uint8_t nc[6] = {10, 35, 5, 40, 85, 100}; const float nr[6] = {0, 0, 0, 0, 0, .8f};
      for (int i = 0; i < 6; i++) { w.nhour[i] = 17 + i; w.ntemp[i] = 11 - i; w.ncloud[i] = nc[i]; w.nrain[i] = nr[i]; w.nnight[i] = 17 + i >= 19; }
      w.dn = 6;
      for (int i = 0; i < 6; i++) { w.dwday[i] = (6 + i) % 7; w.dhi[i] = 12 - i; w.dlo[i] = 4 - i / 2; w.dcloud[i] = 20 + i * 15; w.drain[i] = i == 3 ? 4.2f : 0; w.dwind[i] = i == 1 || i == 3 ? 32 : 16; w.dgust[i] = i == 1 ? 52 : i == 3 ? 68 : 28; }
      for (int i = 0; i < 16; i++) w.rh[i] = 60;
      for (int i = 0; i < 6; i++) { w.nrh[i] = i == 2 ? 98 : 60; w.nwind[i] = i >= 4 ? 34 : 14; w.ngust[i] = i == 4 ? 58 : i == 5 ? 45 : 22; }  // foggy and windy hours, to preview
      w.wind = 8; w.gust = 11; w.dir = 247;
      xSemaphoreTake(wxMutex, portMAX_DELAY); wxData = w; xSemaphoreGive(wxMutex);
      wxVersion = wxVersion + 1;
    }
    if (danger('A') && haveScd30) {  // "A120" = altitude compensation 120 m (stored on the sensor)
      int m = Serial.parseInt();
      scd30.setAltitudeCompensation(constrain(m, 0, 3000));
      Serial.printf("SCD30 altitude set to %d m\n", constrain(m, 0, 3000));
      logEvent("altitude", "altitude compensation %d m", constrain(m, 0, 3000));
    }
    if (c == 'I') { int k = Serial.parseInt(); k = constrain(k, 5, 100); Wire.setClock(k * 1000); Serial.printf("I2C clock %d kHz\n", k); }  // "I20" = 20 kHz (long sensor wires)
    if (c == 'S' && haveScd30) {  // SCD30 settings stored on the sensor
      uint16_t iv = 0, alt = 0, off = 0, asc = 0, frc = 0;
      scd30.getMeasurementInterval(iv); scd30.getAltitudeCompensation(alt); scd30.getTemperatureOffset(off);
      scd30.getAutoCalibrationStatus(asc); scd30.getForceRecalibrationStatus(frc);
      Serial.printf("SCD30 interval %u s, altitude %u m, offset %.2f C, ASC %u, FRC ref %u ppm\n", iv, alt, off / 100.0, asc, frc);
    }
    if (c == 'K') { int k = Serial.parseInt(); themeIdx = (k - 1 + THEME_COUNT) % THEME_COUNT; nextTheme(); }  // "K5" = theme 5
    if (c == 'U') {  // "U/path len\n", then chunks of <= 4096 bytes, each acknowledged with "K" (no flow control on USB CDC)
      String path = Serial.readStringUntil(' ');
      long len = Serial.readStringUntil('\n').toInt();
      File f;
      if (haveSd) {
        for (int i = 1; i < (int)path.length(); i++)
          if (path[i] == '/') SD_MMC.mkdir(path.substring(0, i));
        f = SD_MMC.open(path, FILE_WRITE);
      }
      static uint8_t ubuf[4096];
      long got = 0;
      bool ok = (bool)f;
      Serial.println(ok ? "K" : "UPFAIL no SD card");
      while (ok && got < len) {
        size_t want = min((long)sizeof ubuf, len - got);
        Serial.setTimeout(3000);
        size_t n = Serial.readBytes(ubuf, want);
        Serial.setTimeout(1000);
        if (n != want) { ok = false; break; }
        f.write(ubuf, n);
        got += n;
        Serial.println("K");
      }
      if (f) f.close();
      if (!ok) {  // drain whatever is still coming so it isn't taken as commands
        for (uint32_t t = millis(); millis() - t < 2000;) if (Serial.available()) { Serial.read(); t = millis(); }
      }
      Serial.printf("UPLOADED %s %ld/%ld\n", path.c_str(), got, len);
    }
    if (c == 'w') { wxForce = true; Serial.println("weather: fetching..."); }
    if (c == 'l') for (auto &f : files) Serial.println(f);
    if (c == 'b') {  // "b50" = 50 % manual, "ba" = auto
      if (Serial.peek() == 'a') { Serial.read(); blManual = -1; }
      else { int p = Serial.parseInt(); blManual = constrain(p, 0, 100); }
      updateBacklightTarget();
      Serial.printf("backlight %s, target %.0f %%\n", blManual < 0 ? "auto" : "manual", blTarget * 100);
    }
    if (c == 'r') Serial.printf("last reset: %s, up %lu s, avg %.1f fps since boot, free heap %u, free PSRAM %u\n", resetReason(),
                                millis() / 1000, totalFrames * 1000.0 / millis(), ESP.getFreeHeap(), ESP.getFreePsram());
  }

  if (handleTouch()) return;

  if (gifOpen) {
    int delayMs = 0;
    uint32_t t0 = millis();
    gifRawRow = 0;
    if (!gif.playFrame(false, &delayMs)) {  // last frame (or error): loop until tapped
      perf.resets++;
      perf.lastErr = gif.getLastError();
      gif.reset();
    }
    uint32_t t1 = millis();
    pushGifFrame();
    perf.frames++;
    totalFrames++;
    perf.decodeMs += t1 - t0;
    perf.maxDecode = max(perf.maxDecode, t1 - t0);
    perf.pushMs += millis() - t1;
    perf.wantMs += delayMs;
    int wait = delayMs - (int)(millis() - t0);
    uint32_t until = millis() + max(wait, 0);
    while ((int32_t)(millis() - until) < 0) {  // stay responsive to taps
      if (handleTouch()) return;
      stepBacklight();
      delay(5);
    }
  }

  static uint32_t lastLoop = millis();
  perf.maxGap = max(perf.maxGap, millis() - lastLoop);
  lastLoop = millis();

  if (millis() - lastSensor > 2000) {
    lastSensor = millis();
    uint32_t ts = millis();
    readSensors();
    uint32_t sensMs = millis() - ts;
    updateBacklightTarget();
    if (themed()) {  // redraw only what changed, to keep the GIF smooth
      static char lastKey[64] = "";
      static int lastMin = -2;
      static uint32_t lastWx = 0;
      struct tm t;
      int minute = getLocalTime(&t, 0) ? t.tm_min : -1;
      char key[64];
      snprintf(key, sizeof key, "%.0f %.1f %.0f %.0f %d %d", co2, tempC, rh, lux, histCount, minute);
      if (strcmp(key, lastKey)) { strcpy(lastKey, key); drawAir(); }
      if (!fpsGame && (minute != lastMin || wxVersion != lastWx)) { lastMin = minute; lastWx = wxVersion; drawStrip(); }
    }
    if (wxView && millis() - wxViewAt > 120000) { wxView = 0; drawStrip(); }  // back to the next hours after 2 min
    if (fpsGame && millis() - fpsAt > 5000) { fpsGame = false; fpsCount = fpsHead = 0; drawLayout(); }  // PC script stopped
    Serial.printf("TIMING sensors %lu ms, panel %lu ms, worst: loop %lu, touch %lu, decode %lu, push wait %lu ms\n",
                  sensMs, millis() - ts - sensMs, perf.maxGap, perf.maxTouch, perf.maxDecode, perf.maxWait);
    Serial.printf("CO2 %.0f  T %.1f  RH %.0f  lux %.1f  backlight %.0f %%\n", co2, tempC, rh, lux, blLevel * 100);
    if (perf.frames)
      Serial.printf("PERF %.1f fps (GIF wants %.1f) | decode %lu ms, push %lu ms (rotate %lu) per frame | restarts %lu, err %lu\n",
                    perf.frames * 1000.0 / (millis() - perf.since),
                    perf.wantMs ? perf.frames * 1000.0 / perf.wantMs : 0.0,
                    perf.decodeMs / perf.frames, perf.pushMs / perf.frames, perf.xposeMs / perf.frames, perf.resets, perf.lastErr);
    perf = {0, 0, 0, 0, millis(), 0, 0, 0, 0, 0, 0, 0};
  }
  // Game strip: redraw when the shown session second changes, so the timer
  // ticks evenly however irregularly the PC's lines arrive.
  static long shownSes = -2;
  if (fpsGame && themed() && sessionNow() != shownSes) { shownSes = sessionNow(); drawStrip(); }
  playTick();
  sessTick();
  static uint32_t shownReport = 0;  // the session card: draw it when it goes up, clear it after 2 min
  if (reportAt != shownReport && !fpsGame) {
    shownReport = reportAt;
    drawStrip();
    if (reportSavePending) saveReportBmp();
  } else if (reportAt && !reportShowing() && !fpsGame) {
    reportAt = shownReport = 0;
    drawStrip();
  }
  trackSession();
  static uint32_t lastFlush = 0;
  if (millis() - lastFlush > 2000) { lastFlush = millis(); flushEvents(); }
  // Weather: hours that are both wet and windy flip between rain mm and gust every 3 s
  static uint32_t lastAlt = 0;
  if (!fpsGame && themed() && wxAltNeeded && millis() - lastAlt > 3000) { lastAlt = millis(); wxAlt = !wxAlt; drawStrip(); }
  // Night filter from 19:00 to 07:00 (checked every 10 s; day values until the clock is set)
  static uint32_t lastWarm = 0;
  if (millis() - lastWarm > 10000) {
    lastWarm = millis();
    struct tm t;
    bool night = getLocalTime(&t, 0) && (t.tm_hour >= 19 || t.tm_hour < 7);
    uint16_t g = night ? 230 : 223, b = night ? 154 : 187;
    if (g != warmG || b != warmB) { warmG = g; warmB = b; drawLayout(); }
  }
  stepBacklight();
}
