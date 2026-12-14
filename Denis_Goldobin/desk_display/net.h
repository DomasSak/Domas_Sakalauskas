// WiFi, clock (NTP) and the weather forecast from Windguru, all on a background
// task on core 0 so a slow download never stalls the GIF.
//
// Windguru has no official API; this is the request its own website makes
// (iapi.php, with a Referer header). It returns parallel arrays: hours (from
// initstamp, UTC), TMP (C), TCDC (cloud %), APCP / APCP1 (rain mm), WINDSPD,
// GUST (knots), WINDDIR (degrees). If Windguru changes it, only fetchWeather()
// needs fixing. Serial 'w' fetches now and prints what was parsed.
#pragma once
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

struct Wx {
  int n = 0;                 // hours shown (up to 16, 07..22)
  uint8_t hour[16];
  int8_t temp[16];
  uint8_t cloud[16];
  float rain[16];
  int wind = -1, gust = -1, dir = 0;  // nearest to now
  bool tomorrow = false;     // after 22:00 the strip shows tomorrow
  int nn = 0;                // the next hours from now (big view), up to 6
  uint8_t nhour[6];
  int8_t ntemp[6];
  uint8_t ncloud[6];
  float nrain[6];
  int dn = 0;                // the next days (tomorrow on), up to 6
  uint8_t dwday[6];          // 0 = Sunday
  int8_t dhi[6], dlo[6];
  uint8_t dcloud[6];         // mean cloud cover 08-20
  float drain[6];            // total rain, mm
  uint8_t night[16];         // 1 = that hour is between sunset and sunrise
  uint8_t nnight[6];
  uint8_t rh[16], nrh[6];    // relative humidity %, 255 = not in the forecast (fog icon)
  uint8_t nwind[6], ngust[6];  // km/h, next hours (wind badge)
  uint8_t hwind[16], hgust[16];  // km/h, today's hours
  uint8_t dwind[6], dgust[6];    // km/h, the day's strongest
};

Wx wxData;
SemaphoreHandle_t wxMutex;
volatile uint32_t wxVersion = 0;    // bumped on every update (the strip redraws)
volatile bool wxForce = false;
char wxState[48] = "weather: no wifi set in config.txt";

void copyWeather(Wx &w) {
  xSemaphoreTake(wxMutex, portMAX_DELAY);
  w = wxData;
  xSemaphoreGive(wxMutex);
}

void weatherStatus(char *b, size_t n) {
  xSemaphoreTake(wxMutex, portMAX_DELAY);
  snprintf(b, n, "%s", wxState);
  xSemaphoreGive(wxMutex);
}

void setWxState(const char *s) {
  xSemaphoreTake(wxMutex, portMAX_DELAY);
  snprintf(wxState, sizeof wxState, "%s", s);
  xSemaphoreGive(wxMutex);
  wxVersion = wxVersion + 1;
  Serial.printf("weather: %s\n", s);
}

// Is the sun down at time t at cfg.lat / cfg.lon? NOAA's approximate solar
// position (good to a minute or two), sunrise / sunset at -0.833 deg.
bool sunDown(time_t t) {
  struct tm g;
  gmtime_r(&t, &g);
  double gam = 2 * M_PI / 365 * g.tm_yday, la = cfg.lat * M_PI / 180;
  double eqt = 229.18 * (0.000075 + 0.001868 * cos(gam) - 0.032077 * sin(gam) - 0.014615 * cos(2 * gam) - 0.040849 * sin(2 * gam));
  double decl = 0.006918 - 0.399912 * cos(gam) + 0.070257 * sin(gam) - 0.006758 * cos(2 * gam) + 0.000907 * sin(2 * gam) -
                0.002697 * cos(3 * gam) + 0.00148 * sin(3 * gam);
  double c = cos(90.833 * M_PI / 180) / (cos(la) * cos(decl)) - tan(la) * tan(decl);
  if (c >= 1) return true;    // polar night
  if (c <= -1) return false;  // midnight sun
  double ha = acos(c) * 180 / M_PI, noon = 720 - 4 * cfg.lon - eqt;  // minutes, UTC
  double m = g.tm_hour * 60 + g.tm_min;
  return m < noon - 4 * ha || m > noon + 4 * ha;
}

static float jnum(JsonVariant v, float dflt) { return v.isNull() ? dflt : v.as<float>(); }

bool fetchWeather() {
  WiFiClientSecure client;
  client.setInsecure();  // weather only; no certificate bundle to keep up to date
  HTTPClient http;
  http.useHTTP10(true);  // no chunked encoding, so the JSON can be parsed straight from the stream
  http.setTimeout(15000);
  String url = "https://www.windguru.cz/int/iapi.php?q=forecast&id_spot=" + cfg.spot + "&id_model=" + cfg.model;
  if (!http.begin(client, url)) { setWxState("weather: bad url"); return false; }
  http.addHeader("Referer", "https://www.windguru.cz/" + cfg.spot);
  http.setUserAgent("Mozilla/5.0 (desk display)");
  int code = http.GET();
  if (code != 200) {
    char b[48]; snprintf(b, sizeof b, "weather: windguru http %d", code);
    setWxState(b); http.end(); return false;
  }
  // Read the whole reply into PSRAM first, so it can be printed if it isn't
  // what we expect, and parse it there (also in PSRAM).
  const size_t CAP = 512 * 1024;
  char *body = (char *)ps_malloc(CAP);
  if (!body) { http.end(); setWxState("weather: out of memory"); return false; }
  WiFiClient *st = http.getStreamPtr();
  size_t n = 0;
  for (uint32_t t0 = millis(); (http.connected() || st->available()) && n < CAP - 1 && millis() - t0 < 20000;) {
    int a = st->available();
    if (a > 0) n += st->readBytes(body + n, min((size_t)a, CAP - 1 - n));
    else delay(5);
  }
  body[n] = 0;
  http.end();
  struct SpiRam : ArduinoJson::Allocator {
    void *allocate(size_t s) override { return ps_malloc(s); }
    void deallocate(void *p) override { free(p); }
    void *reallocate(void *p, size_t s) override { return ps_realloc(p, s); }
  } static spiram;
  JsonDocument doc(&spiram);
  DeserializationError err = deserializeJson(doc, body, n);
  if (err) {
    char b[48]; snprintf(b, sizeof b, "weather: json %s (%u bytes)", err.c_str(), (unsigned)n);
    setWxState(b); Serial.printf("reply starts: %.300s\n", body); free(body); return false;
  }
  // The arrays sit in "fcst", or one level deeper ("fcst": {"3": {...}}), or at the top.
  JsonObject f = doc["fcst"];
  if (f["TMP"].isNull()) {
    JsonObject inner;
    for (JsonPair kv : f) if (kv.value()["TMP"].is<JsonArray>()) { inner = kv.value(); break; }
    f = !inner.isNull() ? inner : doc.as<JsonObject>();
  }
  long init = f["initstamp"] | 0L;
  if (!init) init = doc["initstamp"] | 0L;
  if (!init) init = doc["fcst"]["initstamp"] | 0L;
  JsonArray hours = f["hours"], tmp = f["TMP"], tc = f["TCDC"], ws = f["WINDSPD"], gu = f["GUST"], wd = f["WINDDIR"], rha = f["RH"];
  auto rhAt = [&](size_t i) -> uint8_t { return rha.isNull() || rha[i].isNull() ? 255 : (uint8_t)constrain(lroundf(jnum(rha[i], 0)), 0, 100); };
  JsonArray ap = f["APCP1"].isNull() ? f["APCP"] : f["APCP1"];
  if (!init || hours.isNull() || tmp.isNull()) {
    setWxState("weather: unexpected reply");
    Serial.printf("reply (%u bytes) starts: %.400s\n", (unsigned)n, body);
    Serial.print("top-level keys:");
    for (JsonPair kv : doc.as<JsonObject>()) Serial.printf(" %s", kv.key().c_str());
    Serial.println();
    free(body);
    return false;
  }

  time_t now = time(nullptr);
  struct tm tn, td;
  localtime_r(&now, &tn);
  Wx w;
  w.tomorrow = tn.tm_hour >= 22;
  time_t day = now + (w.tomorrow ? 86400 : 0);
  localtime_r(&day, &td);
  long best = LONG_MAX;
  // local day number of a timestamp (days since the epoch in local time)
  struct tm g;
  gmtime_r(&now, &g);
  long tzoff = (long)(now - mktime(&g));
  auto dayNo = [&](time_t t) { return (long)((t + tzoff) / 86400); };
  long today = dayNo(now);
  float dcSum[6] = {}; int dcN[6] = {};
  auto kmh = [](JsonVariant v, float d) { return (uint8_t)constrain(lroundf(jnum(v, d) * 1.852f), 0, 255); };  // knots -> km/h
  bool hourlyRain = !f["APCP1"].isNull();
  time_t prevT = 0;
  for (size_t i = 0; i < hours.size(); i++) {
    time_t t = init + (time_t)(jnum(hours[i], 0) * 3600);
    struct tm lt;
    localtime_r(&t, &lt);
    if (labs((long)(t - now)) < best && !ws[i].isNull()) {  // current wind = nearest forecast hour
      best = labs((long)(t - now));
      w.wind = lroundf(jnum(ws[i], 0)); w.gust = lroundf(jnum(gu[i], w.wind)); w.dir = lroundf(jnum(wd[i], 0));
    }
    int di = (int)(dayNo(t) - today) - 1;  // 0 = tomorrow
    if (di >= 0 && di < 6 && !tmp[i].isNull()) {
      if (di >= w.dn) {  // first sample of a new day
        for (int k = w.dn; k <= di; k++) { w.dwday[k] = (lt.tm_wday + 7 - (di - k)) % 7; w.dhi[k] = -127; w.dlo[k] = 127; w.drain[k] = 0; w.dwind[k] = w.dgust[k] = 0; }
        w.dn = di + 1;
      }
      int8_t tv = (int8_t)lroundf(jnum(tmp[i], 0));
      w.dhi[di] = max(w.dhi[di], tv); w.dlo[di] = min(w.dlo[di], tv);
      w.dwind[di] = max(w.dwind[di], kmh(ws[i], 0)); w.dgust[di] = max(w.dgust[di], kmh(gu[i], jnum(ws[i], 0)));
      if (lt.tm_hour >= 8 && lt.tm_hour <= 20) { dcSum[di] += jnum(tc[i], 0); dcN[di]++; }
      // APCP1 is per hour; APCP is per 3 h, so weight it by the step length
      float step = prevT ? (t - prevT) / 3600.0f : 1;
      if (!ap.isNull()) w.drain[di] += max(0.0f, jnum(ap[i], 0)) * (hourlyRain ? 1 : step / 3);
    }
    prevT = t;
    if (t > now - 3600 && w.nn < 6 && !tmp[i].isNull()) {  // next hours, from the current one
      w.nhour[w.nn] = lt.tm_hour;
      w.ntemp[w.nn] = (int8_t)lroundf(jnum(tmp[i], 0));
      w.ncloud[w.nn] = (uint8_t)constrain(lroundf(jnum(tc[i], 0)), 0, 100);
      w.nrain[w.nn] = ap.isNull() ? 0.0f : max(0.0f, jnum(ap[i], 0));
      w.nnight[w.nn] = sunDown(t);
      w.nrh[w.nn] = rhAt(i);
      w.nwind[w.nn] = kmh(ws[i], 0);
      w.ngust[w.nn] = kmh(gu[i], jnum(ws[i], 0));
      w.nn++;
    }
    if (lt.tm_yday != td.tm_yday || lt.tm_year != td.tm_year || lt.tm_hour < 7 || lt.tm_hour > 22 || w.n >= 16) continue;
    w.hour[w.n] = lt.tm_hour;
    w.temp[w.n] = (int8_t)lroundf(jnum(tmp[i], 0));
    w.cloud[w.n] = (uint8_t)constrain(lroundf(jnum(tc[i], 0)), 0, 100);
    w.rain[w.n] = ap.isNull() ? 0.0f : max(0.0f, jnum(ap[i], 0));
    w.night[w.n] = sunDown(t);
    w.rh[w.n] = rhAt(i);
    w.hwind[w.n] = kmh(ws[i], 0);
    w.hgust[w.n] = kmh(gu[i], jnum(ws[i], 0));
    w.n++;
  }
  for (int k = 0; k < w.dn; k++) w.dcloud[k] = dcN[k] ? (uint8_t)lroundf(dcSum[k] / dcN[k]) : 0;
  if (w.dn && w.dhi[w.dn - 1] == -127) w.dn--;
  free(body);
  xSemaphoreTake(wxMutex, portMAX_DELAY);
  wxData = w;
  snprintf(wxState, sizeof wxState, "weather: %d hours", w.n);
  xSemaphoreGive(wxMutex);
  wxVersion = wxVersion + 1;
  Serial.printf("weather: %d hours for %s, wind %d kn G%d %d deg\n", w.n, w.tomorrow ? "tomorrow" : "today", w.wind, w.gust, w.dir);
  for (int i = 0; i < w.n; i++)
    Serial.printf("  %02d:00  %3d C  cloud %3d %%  rain %.1f mm\n", w.hour[i], w.temp[i], w.cloud[i], w.rain[i]);
  return true;
}

void netTask(void *) {
  uint32_t next = 0;
  bool said = false;
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(1000));
    if (WiFi.status() != WL_CONNECTED) {
      if (!said) { setWxState("weather: connecting to wifi..."); said = true; }
      continue;
    }
    if (said) { Serial.printf("wifi: connected, ip %s\n", WiFi.localIP().toString().c_str()); said = false; }
    if (time(nullptr) < 1700000000) continue;  // wait for the clock (NTP)
    if (!cfg.spot.length()) { setWxState("weather: set windguru_spot in config.txt"); vTaskDelay(pdMS_TO_TICKS(600000)); continue; }
    if (wxForce || (int32_t)(millis() - next) >= 0) {
      wxForce = false;
      bool ok = fetchWeather();
      next = millis() + (ok ? 60 : 10) * 60000UL;  // hourly; retry in 10 min after a failure
    }
  }
}

void startNet() {
  wxMutex = xSemaphoreCreateMutex();
  if (!cfg.ssid.length()) { Serial.println("wifi: not configured"); return; }
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(cfg.ssid.c_str(), cfg.pass.c_str());
  configTzTime(cfg.tz.c_str(), "pool.ntp.org", "time.google.com");
  xTaskCreatePinnedToCore(netTask, "net", 12288, nullptr, 1, nullptr, 0);
}
