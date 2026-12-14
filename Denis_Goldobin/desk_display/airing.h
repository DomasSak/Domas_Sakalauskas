// Window airing detection.
//
// An opened window shows up in the CO2 curve as a drop of 80+ ppm within
// ~1.5 min (from 650+ ppm); normal readings move < 35 ppm/min. While airing, the
// air card says "airing N min, -X". The board also judges when the airing has
// done its job (CO2 down to 650 ppm: fresh; the room 2 C cooler: cold; CO2 no
// longer falling: aired), which is logged, not shown. CO2 rising again for ~3 min
// means the window was closed; each airing is then logged to
// /log/data/airings.csv. Thresholds were tuned on the logs of 2026-10-17/18
// (the board's raw logs, not included in this repo).
#pragma once

constexpr int AIR_OPEN_DROP = 80, AIR_OPEN_MIN = 650, AIR_FRESH = 650;
constexpr float AIR_COLD = 2.0f;

struct AirSample { time_t u; uint32_t ms; float c, t, h; };
constexpr int AIR_RING = 12;
AirSample airS[AIR_RING];
int airN = 0;  // readings seen; the newest is airAt(0)
const AirSample &airAt(int k) { return airS[(airN - 1 - k + AIR_RING * 4) % AIR_RING]; }

enum AirCue : uint8_t { CUE_NONE, CUE_FRESH, CUE_COLD, CUE_SETTLED };
struct Airing {
  bool open = false;
  AirCue cue = CUE_NONE;
  uint32_t startMs = 0, cueMs = 0;
  float c0 = 0, t0 = 0, h0 = 0, cmin = 0, tmin = 0, hmin = 0;
} airState;

float airSlope(int n) {  // CO2 trend over the newest n readings, ppm per minute (least squares)
  if (airN < n) return 0;
  float mx = 0, my = 0;
  for (int k = 0; k < n; k++) { mx -= (airAt(0).ms - airAt(k).ms) / 60000.0f; my += airAt(k).c; }
  mx /= n; my /= n;
  float sxy = 0, sxx = 0;
  for (int k = 0; k < n; k++) {
    float x = -((airAt(0).ms - airAt(k).ms) / 60000.0f) - mx;  // negate after the division: the ms difference is unsigned
    sxy += x * (airAt(k).c - my); sxx += x * x;
  }
  return sxx > 0 ? sxy / sxx : 0;
}

// airings.csv: start_time,start_unix,end_time,end_unix,duration_s,co2_start_ppm,co2_min_ppm,co2_end_ppm,
//              temp_start_c,temp_min_c,rh_start_pct,rh_min_pct,cue,cue_after_s,end_reason
void airingEnd(const char *why) {
  airState.open = false;
  long dur = (long)((millis() - airState.startMs) / 1000);
  const AirSample &n = airAt(0);
  Serial.printf("airing: over (%s) after %ld s, CO2 %.0f -> %.0f\n", why, dur, airState.c0, airState.cmin);
  if (!haveSd || !clockSet()) return;
  time_t end = time(nullptr), start = end - dur;
  char a[32], b[32];
  struct tm t;
  localtime_r(&start, &t); strftime(a, sizeof a, "%Y-%m-%dT%H:%M:%S%z", &t);
  localtime_r(&end, &t); strftime(b, sizeof b, "%Y-%m-%dT%H:%M:%S%z", &t);
  const char *path = "/log/data/airings.csv";
  bool fresh = !SD_MMC.exists(path);
  File f = SD_MMC.open(path, FILE_APPEND);
  if (!f) return;
  if (fresh) f.print("start_time,start_unix,end_time,end_unix,duration_s,co2_start_ppm,co2_min_ppm,co2_end_ppm,"
                     "temp_start_c,temp_min_c,rh_start_pct,rh_min_pct,cue,cue_after_s,end_reason\n");
  static const char *CUES[] = {"", "fresh", "cold", "aired"};
  char cueAfter[12] = "";
  if (airState.cue) snprintf(cueAfter, sizeof cueAfter, "%ld", (long)((airState.cueMs - airState.startMs) / 1000));
  f.printf("%s,%ld,%s,%ld,%ld,%.0f,%.0f,%.0f,%.2f,%.2f,%.1f,%.1f,%s,%s,%s\n", a, (long)start, b, (long)end, dur,
           airState.c0, airState.cmin, n.c, airState.t0, airState.tmin, airState.h0, airState.hmin, CUES[airState.cue], cueAfter, why);
  f.close();
}

// Called with every new SCD30 reading (raw, every 30 s).
void airingUpdate(float c, float t, float h) {
  uint32_t ms = millis();
  airS[airN % AIR_RING] = {time(nullptr), ms, c, t, h};
  airN++;
  int have = min(airN, AIR_RING);
  if (!airState.open) {
    float cp = 0;
    for (int k = 1; k < have; k++) if (ms - airAt(k).ms <= 95000) cp = max(cp, airAt(k).c);
    if (cp - c < AIR_OPEN_DROP || cp < AIR_OPEN_MIN) return;
    int kb = 1;  // the level before opening: the highest reading of the last ~3.5 min
    for (int k = 1; k < have; k++) if (ms - airAt(k).ms <= 200000 && airAt(k).c > airAt(kb).c) kb = k;
    const AirSample &b = airAt(kb);
    airState = Airing{};
    airState.open = true;
    airState.startMs = b.ms;
    airState.c0 = b.c; airState.t0 = b.t; airState.h0 = b.h;
    airState.cmin = c; airState.tmin = t; airState.hmin = h;
    Serial.printf("airing: window opened (CO2 %.0f -> %.0f)\n", b.c, c);
    return;
  }
  airState.cmin = min(airState.cmin, c); airState.tmin = min(airState.tmin, t); airState.hmin = min(airState.hmin, h);
  float el = (ms - airState.startMs) / 60000.0f;
  if (airState.cue == CUE_NONE) {
    if (c <= AIR_FRESH) airState.cue = CUE_FRESH;
    else if (airState.t0 - t >= AIR_COLD) airState.cue = CUE_COLD;
    else if (el >= 8 && airSlope(8) > -3) airState.cue = CUE_SETTLED;  // the window won't do much more
    if (airState.cue) airState.cueMs = ms;
  }
  bool closed = el >= 4 && airSlope(6) >= 3 && c >= airState.cmin + 30;  // rising again for ~3 min
  if (closed || el > 90) airingEnd(closed ? "co2 rising" : "timeout");
}

// The air card's line while airing ("airing 6 min, -870"). The cue is only logged.
bool airingText(char *b, size_t n) {
  if (!airState.open) return false;
  snprintf(b, n, "airing %d min, %+.0f", (int)((millis() - airState.startMs) / 60000), airAt(0).c - airState.c0);
  return true;
}

// The onboard RGB LED (WS2812 on IO40) isn't used. It keeps its last colour
// through a reset, so switch it off once at boot.
void ledOff() { rgbLedWrite(40, 0, 0, 0); }