// Minutes played per day for the last 7 days (week heatmap on the game strip).
// Counted once a minute while the PC reports a game; kept in NVS ("play").
#pragma once
#include <Preferences.h>

struct PlayWeek { long day = -1; uint16_t min[7] = {}; };  // min[6] = today
PlayWeek playWeek;
Preferences playPrefs;
bool playDemo = false;  // 'y' preview data: never written to NVS

long localDay() {  // days since epoch of the local date (-1 until the clock is set)
  struct tm t;
  if (!getLocalTime(&t, 0)) return -1;
  t.tm_hour = 12; t.tm_min = t.tm_sec = 0;
  return (long)(mktime(&t) / 86400);
}

void playShift(long day) {  // move the window so min[6] is `day`
  if (day < 0) return;
  if (playWeek.day < 0 || day - playWeek.day >= 7 || day < playWeek.day) { memset(playWeek.min, 0, sizeof playWeek.min); playWeek.day = day; return; }
  long k = day - playWeek.day;
  if (!k) return;
  memmove(playWeek.min, playWeek.min + k, (7 - k) * sizeof(uint16_t));
  memset(playWeek.min + 7 - k, 0, k * sizeof(uint16_t));
  playWeek.day = day;
}

void playLoad() {
  playPrefs.begin("play", false);
  if (playPrefs.getBytesLength("week") == sizeof playWeek) playPrefs.getBytes("week", &playWeek, sizeof playWeek);
}

void playTick() {  // call from loop(); adds a minute to today while a game runs
  static uint32_t last = 0;
  static uint8_t unsaved = 0;
  if (millis() - last < 60000) return;
  last = millis();
  if (playDemo) return;
  if (!fpsGame) {
    if (unsaved) { playPrefs.putBytes("week", &playWeek, sizeof playWeek); unsaved = 0; }
    return;
  }
  long d = localDay();
  if (d < 0) return;
  playShift(d);
  if (playWeek.min[6] < 1440) playWeek.min[6]++;
  if (++unsaved >= 5) { playPrefs.putBytes("week", &playWeek, sizeof playWeek); unsaved = 0; }  // every 5 min of play
}

// ---------- session report ----------
// When a game of 5+ min ends, the weather strip shows a report card for 2 min
// (tap to close): duration, average FPS and 1% lows, dips, and what the session
// did to the room. Shorter "sessions" (launchers, overlays) get no card. The card
// is also saved as a picture: /log/sessions/YYYY-MM-DD_HHMM.bmp.
constexpr long REPORT_MIN_S = 300;
constexpr uint32_t REPORT_SHOW_MS = 120000;

struct SessReport {
  long dur = 0;              // s
  time_t start = 0, end = 0;  // 0 if the clock wasn't set
  float fpsAvg = NAN, low1Avg = NAN, fpsMin = NAN;
  int dips = 0;              // times FPS fell below min(60, 75 % of the average)
  float co2a = NAN, co2b = NAN, ta = NAN, tb = NAN;
};
SessReport report;
uint32_t reportAt = 0;        // when the card went up; 0 = no card
bool reportSavePending = false;

struct { double sum = 0, lowSum = 0; int n = 0, lowN = 0, dips = 0; float minF = 1e9; bool below = false; } sessAcc;

bool reportShowing() { return reportAt && millis() - reportAt < REPORT_SHOW_MS && !fpsGame; }

void sessFps(float fps, float low1) {  // every "FPS ..." line while a game runs
  if (fps < 0) return;
  sessAcc.sum += fps; sessAcc.n++;
  if (low1 > 0) { sessAcc.lowSum += low1; sessAcc.lowN++; }
  if (sessAcc.n > 30) {  // past the loading screen
    sessAcc.minF = min(sessAcc.minF, fps);
    float thr = min(60.0f, .75f * (float)(sessAcc.sum / sessAcc.n));
    bool b = fps < thr;
    if (b && !sessAcc.below) sessAcc.dips++;
    sessAcc.below = b;
  }
}

void sessTick() {  // call from loop(): notices games starting and ending
  static bool was = false;
  static uint32_t startMs = 0;
  static long s0 = 0, lastS = 0;
  static float c0 = NAN, t0 = NAN;
  static time_t start = 0;
  if (fpsGame && sessionS >= 0) lastS = sessionS;
  if (fpsGame == was) return;
  was = fpsGame;
  if (fpsGame) {
    sessAcc = {};
    startMs = millis(); s0 = max(0L, sessionS); lastS = s0;
    c0 = co2; t0 = tempC;
    start = time(nullptr) - s0;
    reportAt = 0;
    return;
  }
  long dur = max(lastS, s0 + (long)((millis() - startMs) / 1000));
  if (dur < REPORT_MIN_S || !sessAcc.n) return;
  report = SessReport{};
  report.dur = dur;
  if (start >= 1700000000) { report.start = start; report.end = time(nullptr); }
  report.fpsAvg = sessAcc.sum / sessAcc.n;
  if (sessAcc.lowN) report.low1Avg = sessAcc.lowSum / sessAcc.lowN;
  if (sessAcc.minF < 1e8) report.fpsMin = sessAcc.minF;
  report.dips = sessAcc.dips;
  report.co2a = c0; report.co2b = co2; report.ta = t0; report.tb = tempC;
  reportAt = millis();
  reportSavePending = report.end != 0;
}
