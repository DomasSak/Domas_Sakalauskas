// Drawing helpers shared by the themes. Themes draw in screen coordinates
// (480x320 landscape) into a sprite whose top-left corner sits at (OX, OY);
// these helpers do the offset. Text uses the smooth fonts in fonts.h and
// blends its edges into whatever is already in the sprite.
#pragma once

constexpr int VENT_PPM = 1200;  // time to air out: prediction, status, guide line, red dots
TFT_eSprite *S_ = nullptr;
int wxView = 0;                 // weather strip: 0 = next 6 hours, 1 = next 6 days, 2 = today hourly
uint32_t wxViewAt = 0;
int OX = 0, OY = 0;

uint16_t spritePixel(uint16_t x, uint16_t y) { return S_->readPixel(x, y); }

void target(TFT_eSprite &s, int ox, int oy) {
  S_ = &s; OX = ox; OY = oy;
  s.setCallback(spritePixel);
  s.setTextWrap(false, false);  // text near the right edge must not wrap to a new line
}

constexpr uint16_t rgb(uint8_t r, uint8_t g, uint8_t b) { return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3); }

uint16_t mix565(uint16_t a, uint16_t b, float t) {
  int r = ((a >> 11) & 31) + (((b >> 11) & 31) - ((a >> 11) & 31)) * t;
  int g = ((a >> 5) & 63) + (((b >> 5) & 63) - ((a >> 5) & 63)) * t;
  int bl = (a & 31) + ((b & 31) - (a & 31)) * t;
  return (r << 11) | (g << 5) | bl;
}

void rect(float x, float y, float w, float h, uint16_t c) {
  int x0 = lroundf(x), y0 = lroundf(y), x1 = lroundf(x + w), y1 = lroundf(y + h);
  if (x1 <= x0 && w > 0.3f) x1 = x0 + 1;  // hairlines stay visible
  if (y1 <= y0 && h > 0.3f) y1 = y0 + 1;
  if (x1 > x0 && y1 > y0) S_->fillRect(x0 - OX, y0 - OY, x1 - x0, y1 - y0, c);
}

void rrect(float x, float y, float w, float h, float r, uint16_t c) {
  if (w < 1 || h < 1) return;  // empty bar (0 %)
  int ri = (int)min(r, min(w, h) / 2);
  S_->fillSmoothRoundRect(lroundf(x) - OX, lroundf(y) - OY, lroundf(w), lroundf(h), ri, c);
}

void line(float x0, float y0, float x1, float y1, float w, uint16_t c) {
  S_->drawWideLine(x0 - OX, y0 - OY, x1 - OX, y1 - OY, w, c);
}

void spot(float cx, float cy, float r, uint16_t c) { S_->drawSpot(cx - OX, cy - OY, r, c); }

void tri(float x0, float y0, float x1, float y1, float x2, float y2, uint16_t c) {
  S_->fillTriangle(lroundf(x0) - OX, lroundf(y0) - OY, lroundf(x1) - OX, lroundf(y1) - OY, lroundf(x2) - OX, lroundf(y2) - OY, c);
}

// ---------- text ----------
static int cpLen(const char *p) {
  uint8_t c = *p;
  return c < 0x80 ? 1 : (c >> 5) == 6 ? 2 : (c >> 4) == 14 ? 3 : 4;
}

// Width of s with `sp` extra pixels between characters (font already loaded).
static float spacedWidth(const char *s, float sp) {
  float w = 0;
  int n = 0;
  char buf[5];
  for (const char *p = s; *p;) {
    int l = cpLen(p);
    memcpy(buf, p, l); buf[l] = 0;
    w += buf[0] == ' ' ? S_->textWidth("  ") * .6f : S_->textWidth(buf);  // a lone space measures 0 (no ink); use its advance
    p += l; n++;
  }
  return n ? w + sp * (n - 1) : 0;
}

// Draw s at baseline y; align 'l', 'r' or 'm'; sp = letter spacing. Returns the width.
float text(const uint8_t *f, const char *s, float x, float y, uint16_t col, char al = 'l', float sp = 0) {
  S_->loadFont(f);
  S_->setTextColor(col, col);  // edges blend with the pixel underneath (callback)
  S_->setTextDatum(L_BASELINE);
  float w = sp ? spacedWidth(s, sp) : S_->textWidth(s);
  float x0 = al == 'r' ? x - w : al == 'm' ? x - w / 2 : x;
  if (!sp) {
    S_->drawString(s, lroundf(x0) - OX, lroundf(y) - OY);
  } else {
    char buf[5];
    for (const char *p = s; *p;) {
      int l = cpLen(p);
      memcpy(buf, p, l); buf[l] = 0;
      S_->drawString(buf, lroundf(x0) - OX, lroundf(y) - OY);
      x0 += (buf[0] == ' ' ? S_->textWidth("  ") * .6f : S_->textWidth(buf)) + sp;
      p += l;
    }
  }
  S_->unloadFont();
  return w;
}

float textW(const uint8_t *f, const char *s, float sp = 0) {
  S_->loadFont(f);
  float w = sp ? spacedWidth(s, sp) : S_->textWidth(s);
  S_->unloadFont();
  return w;
}

void upper(char *s) { for (; *s; s++) *s = toupper(*s); }

// ---------- data shared by the themes ----------
// Mean of n equal buckets over the last `span` samples of a ring buffer
// (oldest first). Buckets with no data are NAN.
void ringSeries(const float *ring, int len, int head, int count, int span, float *out, int n) {
  for (int i = 0; i < n; i++) {
    int a = (int64_t)i * span / n, b = max(a + 1, (int)((int64_t)(i + 1) * span / n));
    float s = 0; int k = 0;
    for (int j = a; j < b; j++) {
      int age = span - 1 - j;
      if (age >= count) continue;
      s += ring[(head - 1 - age + len * 2) % len]; k++;
    }
    out[i] = k ? s / k : NAN;
  }
}

void co2Series(float *out, int n) { ringSeries(hist, HIST_LEN, histHead, histCount, HIST_SHOW_MIN, out, n); }
void fpsSeries(float *out, int n) { ringSeries(fpsHist, FPS_HIST, fpsHead, fpsCount, FPS_HIST, out, n); }

// Graph scales: CO2 400 .. at least 1400 (steps of 200), FPS 0 .. at least 60 (steps of 30).
void co2Scale(const float *v, int n, int &lo, int &hi) {
  float m = 0;
  for (int i = 0; i < n; i++) if (!isnan(v[i])) m = max(m, v[i]);
  lo = 400; hi = max(1400, (int)ceilf(m / 200) * 200);
}

int fpsTop() {
  float m = 0;
  for (int i = 0; i < min(fpsCount, FPS_HIST); i++) m = max(m, fpsHist[i]);
  return max(60, (int)ceilf(m / 30) * 30);
}

void fpsMinMax(int &lo, int &hi) {
  int n = min(fpsCount, FPS_HIST);
  float a = n ? 1e9 : 0, b = 0;
  for (int i = 0; i < n; i++) { a = min(a, fpsHist[i]); b = max(b, fpsHist[i]); }
  lo = lroundf(a); hi = lroundf(b);
}

// y of value v in a graph box (y, h), clamped to the box.
float ycl(float v, float lo, float hi, float y, float h) {
  return y + h - (constrain(v, lo, hi) - lo) / (hi - lo) * h;
}

// Scale of a CO2 graph whose plot is (x, y, w, h): top and bottom values
// right-aligned in a column just right of it (at x + w + 30), and unlabelled
// dashed guide lines at 1200 ppm (time to air out) and 2000 ppm.
void co2Axis(float x, float y, float w, float h, int lo, int hi, const uint8_t *f, uint16_t lineC, uint16_t txtC, float sp = 0, bool lines = true) {
  char b[8];
  float lx = x + w + 30;
  snprintf(b, sizeof b, "%d", hi); text(f, b, lx, y + 8, txtC, 'r', sp);
  snprintf(b, sizeof b, "%d", lo); text(f, b, lx, y + h, txtC, 'r', sp);
  if (!lines) return;
  for (int g : {1200, 2000}) {
    if (g <= lo || g >= hi) continue;
    float yy = ycl(g, lo, hi, y, h);
    for (float xx = x; xx < x + w; xx += 5) rect(xx, yy, 2, 1, lineC);
  }
}

// Minutes until CO2 reaches VENT_PPM at the trend of the last 20 minutes
// (least squares over the 30 s samples); -1 if it isn't rising.
int co2EtaMin() {
  int n = min(histCount, 40);
  if (n < 10 || isnan(co2)) return -1;
  float sx = 0, sy = 0, sxx = 0, sxy = 0;
  for (int i = 0; i < n; i++) {
    float x = i - (n - 1), y = hist[(histHead - 1 - (n - 1 - i) + HIST_LEN) % HIST_LEN];
    sx += x; sy += y; sxx += x * x; sxy += x * y;
  }
  float slope = (n * sxy - sx * sy) / (n * sxx - sx * sx) * 2;  // ppm per minute
  if (slope < 0.5f) return -1;
  return (int)((VENT_PPM - co2) / slope);
}

// The one-line prediction shown in the air card.
void predictText(char *b, size_t n) {
  int eta = co2EtaMin();
  if (!isnan(co2) && co2 >= VENT_PPM) snprintf(b, n, "above %d ppm", VENT_PPM);
  else if (eta < 0 || eta >= 180) snprintf(b, n, "co2 steady");
  else snprintf(b, n, "%d in ~%d min", VENT_PPM, eta);
}

// 0 good, 1 air out (from VENT_PPM), 2 bad (from 2000 ppm).
int airLevel() { return isnan(co2) || co2 < VENT_PPM ? 0 : co2 < 2000 ? 1 : 2; }

void fmtSession(char *b, size_t n, long s) {
  if (s < 0) snprintf(b, n, "--");
  else if (s < 3600) snprintf(b, n, "%ld:%02ld", s / 60, s % 60);
  else snprintf(b, n, "%ld:%02ld:%02ld", s / 3600, s / 60 % 60, s % 60);
}

// Lux for display: "85", "1234", "89k" (5 digits don't fit the cards).
void fmtLux(char *b, size_t n, const char *suffix = "") {
  if (isnan(lux)) snprintf(b, n, "--%s", suffix);
  else if (lux >= 10000) snprintf(b, n, "%.0fk%s", lux / 1000, suffix);
  else snprintf(b, n, "%.0f%s", lux, suffix);
}

// Session seconds, counted on from the last PC line (they arrive every 1-2 s).
long sessionNow() { return sessionS < 0 ? -1 : sessionS + (long)((millis() - fpsAt) / 1000); }

bool mouseKnown() { return mouseBatt >= 0 && millis() - mouseAt < 180000; }

// "07:42 · SAT 10 OCT" (or "--:--" before the clock is set)
void clockText(char *b, size_t n, bool caps) {
  struct tm t;
  if (!getLocalTime(&t, 0)) { snprintf(b, n, "--:--"); return; }
  strftime(b, n, "%H:%M \xC2\xB7 %a %d %b", &t);
  if (caps) upper(b);
}

// ---------- 5x7 dot-matrix digits (Nothing theme) ----------
// Columns, LSB = top row, like the board's GLCD font.
const uint8_t DOT5x7[][5] = {
  {0x3E, 0x51, 0x49, 0x45, 0x3E}, {0x00, 0x42, 0x7F, 0x40, 0x00}, {0x42, 0x61, 0x51, 0x49, 0x46}, {0x21, 0x41, 0x45, 0x4B, 0x31},
  {0x18, 0x14, 0x12, 0x7F, 0x10}, {0x27, 0x45, 0x45, 0x45, 0x39}, {0x3C, 0x4A, 0x49, 0x49, 0x30}, {0x01, 0x71, 0x09, 0x05, 0x03},
  {0x36, 0x49, 0x49, 0x49, 0x36}, {0x06, 0x49, 0x49, 0x29, 0x1E},
};
const uint8_t DOT_COLON[5] = {0x00, 0x36, 0x36, 0x00, 0x00}, DOT_MINUS[5] = {0x08, 0x08, 0x08, 0x08, 0x08};

// Returns the width. Characters other than 0-9, ':' and '-' are blank.
float dotText(const char *s, float x, float y, float pitch, uint16_t c, char al = 'l') {
  int n = strlen(s);
  float w = n * 6 * pitch - pitch;
  if (al == 'r') x -= w;
  for (int k = 0; k < n; k++) {
    const uint8_t *g = isdigit(s[k]) ? DOT5x7[s[k] - '0'] : s[k] == ':' ? DOT_COLON : s[k] == '-' ? DOT_MINUS : nullptr;
    if (!g) continue;
    for (int cx = 0; cx < 5; cx++)
      for (int cy = 0; cy < 7; cy++)
        if (g[cx] >> cy & 1) spot(x + (k * 6 + cx) * pitch, y + cy * pitch, pitch * 0.42f, c);
  }
  return w;
}

// ---------- weather (shared by all themes) ----------
enum WxKind { WX_SUN, WX_PART, WX_CLOUD, WX_RAIN, WX_SNOW, WX_FOG };
WxKind wxKind(int cloud, float rain) { return rain >= 0.2f ? WX_RAIN : cloud < 30 ? WX_SUN : cloud < 70 ? WX_PART : WX_CLOUD; }
// With temperature and humidity: snow when it precipitates at or below +1 C,
// fog when the air is saturated (>= 97 % rh) and dry otherwise. rh < 0 = unknown.
WxKind wxKind(int cloud, float rain, int temp, int rh) {
  if (rain >= 0.2f && temp <= 1) return WX_SNOW;
  if (rain < 0.2f && rh >= 97) return WX_FOG;
  return wxKind(cloud, rain);
}

void cloudShape(float cx, float cy, float s, uint16_t c) {
  spot(cx - 0.35f * s, cy + 0.1f * s, 0.32f * s, c);
  spot(cx + 0.05f * s, cy - 0.12f * s, 0.42f * s, c);
  spot(cx + 0.42f * s, cy + 0.12f * s, 0.3f * s, c);
  rect(cx - 0.35f * s, cy + 0.1f * s, 0.77f * s, 0.32f * s, c);
}

// Blend an 8-bit alpha mask (box x box) centred at (cx, cy) in colour col.
void blendMask(const uint8_t *m, int box, float cx, float cy, uint16_t col) {
  if (!m) return;
  int x0 = lroundf(cx - box / 2.0f) - OX, y0 = lroundf(cy - box / 2.0f) - OY;
  for (int j = 0; j < box; j++)
    for (int i = 0; i < box; i++) {
      uint8_t a = pgm_read_byte(m + j * box + i);
      if (!a) continue;
      int x = x0 + i, y = y0 + j;
      if (x < 0 || y < 0 || x >= S_->width() || y >= S_->height()) continue;
      S_->drawPixel(x, y, a == 255 ? col : S_->alphaBlend(a, col, S_->readPixel(x, y)));
    }
}

// Weather icon from the pre-rendered masks in icons.h (nearest size to s).
// outline: hollow shapes. night: a moon instead of the sun. bg is unused
// (cut-outs are in the masks) and kept so the themes' calls stay the same.
void wxIcon(WxKind k, float cx, float cy, float s, uint16_t sun, uint16_t cloud, uint16_t rain, bool outline, uint16_t bg, bool night = false, uint16_t moon = 0) {
  int kind = k == WX_SUN ? 0 : k == WX_PART ? 1 : k == WX_CLOUD ? 2 : k == WX_RAIN ? 3 : k == WX_SNOW ? 6 : 7;
  if (night && kind <= 1) kind += 4;
  int si = 0;
  for (int i = 1; i < 4; i++) if (fabsf(ICON_SIZES[i] - s) < fabsf(ICON_SIZES[si] - s)) si = i;
  const IconMask &ic = ICONS[kind][outline ? 1 : 0][si];
  blendMask(ic.layer[0], ic.box, cx, cy, kind >= 4 ? moon : sun);
  blendMask(ic.layer[1], ic.box, cx, cy, cloud);
  blendMask(ic.layer[2], ic.box, cx, cy, kind == 7 ? cloud : rain);  // fog bars in the cloud colour
}
struct WxStyle {
  const uint8_t *hourF, *tempF, *smallF;
  uint16_t text, dim, sun, cloud, rain, bar0, nowBg, bg;
  bool outline, nowDot;
  float sp;  // letter spacing of the small font
  const uint8_t *bigF;  // temperatures in the big (next hours) view
  uint16_t windC, stormC;  // wind badge / gust text: windy, stormy
};

// Windy: gusts from 35 km/h (Beaufort 5-6) or wind from 25 km/h; stormy: gusts from 50 km/h.
inline bool isWindy(int wind, int gust) { return gust >= 35 || wind >= 25; }
constexpr int STORMY_GUST = 50;  // Beaufort 7 (near gale): walking against it is hard
// Where rain and wind both apply, the line under the temperature alternates (loop() flips wxAlt every 3 s).
bool wxAlt = false, wxAltNeeded = false;

// The next hours, big: hour, icon, temperature, cloud cover, rain (y0 = 186).
void weatherBig(const WxStyle &st, float x0, float y0) {
  Wx w;
  copyWeather(w);
  if (w.nn == 0) {
    char b[64];
    weatherStatus(b, sizeof b);
    text(st.smallF, b, 240, y0 + 70, st.dim, 'm', st.sp);
    return;
  }
  float cw = 448.0f / w.nn;
  char b[16];
  for (int i = 0; i < w.nn; i++) {
    float cx = x0 + i * cw + cw / 2;
    if (i == 0) {
      if (st.nowDot) spot(cx, y0 + 26, 2.2f, st.nowBg);
      else rect(x0 + 2, y0 + 24, cw - 4, 102, st.nowBg);
    }
    if (i == 0) snprintf(b, sizeof b, "now"); else snprintf(b, sizeof b, "%02d:00", w.nhour[i]);
    text(st.hourF, b, cx, y0 + 38, st.dim, 'm', st.sp);
    wxIcon(wxKind(w.ncloud[i], w.nrain[i], w.ntemp[i], w.nrh[i] == 255 ? -1 : w.nrh[i]), cx, y0 + 60, 22, st.sun, st.cloud, st.rain, st.outline, st.bg, w.nnight[i], st.text);
    snprintf(b, sizeof b, "%d\xC2\xB0", w.ntemp[i]);
    text(st.bigF, b, cx, y0 + 98, st.text, 'm');
    snprintf(b, sizeof b, "%d%%", w.ncloud[i]);
    text(st.smallF, b, cx, y0 + 112, st.dim, 'm', st.sp);
    if (w.nrain[i] > 0.05f) {
      snprintf(b, sizeof b, "%.1f mm", w.nrain[i]);
      text(st.smallF, b, cx, y0 + 125, st.rain, 'm', st.sp);
    }
  }
}



// Today's hours (07..22), y0 = top of the strip box (186).
void weatherColumns(const WxStyle &st, float x0, float y0) {
  Wx w;
  copyWeather(w);
  if (w.n == 0) {
    char b[64];
    weatherStatus(b, sizeof b);
    text(st.smallF, b, 240, y0 + 70, st.dim, 'm', st.sp);
    return;
  }
  float cw = 448.0f / w.n;
  struct tm t;
  int nowH = getLocalTime(&t, 0) && !w.tomorrow ? t.tm_hour : -1;
  char b[16];
  for (int i = 0; i < w.n; i++) {
    float cx = x0 + i * cw + cw / 2;
    if (w.hour[i] == nowH || (w.n < 16 && nowH > w.hour[i] && (i + 1 == w.n || nowH < w.hour[i + 1]))) {
      if (st.nowDot) spot(cx, y0 + 26, 2.2f, st.nowBg);
      else rect(x0 + i * cw, y0 + 26, cw, 98, st.nowBg);
    }
    snprintf(b, sizeof b, "%02d", w.hour[i]);
    text(st.hourF, b, cx, y0 + 36, st.dim, 'm', st.sp);
    wxIcon(wxKind(w.cloud[i], w.rain[i], w.temp[i], w.rh[i] == 255 ? -1 : w.rh[i]), cx, y0 + 52, 13, st.sun, st.cloud, st.rain, st.outline, st.bg, w.night[i], st.text);
    snprintf(b, sizeof b, "%d\xC2\xB0", w.temp[i]);
    if (textW(st.tempF, b) > cw - 3) snprintf(b, sizeof b, "%d", w.temp[i]);  // e.g. -15 next to -10: drop the degree sign
    text(st.tempF, b, cx, y0 + 78, st.text, 'm');
    if (isWindy(w.hwind[i], w.hgust[i])) {  // windy hour: the gust badge instead of the cloud cover
      const IconMask &wm = ICONS[8][0][0];
      blendMask(wm.layer[0], wm.box, cx, y0 + 88, w.hgust[i] >= STORMY_GUST ? st.stormC : st.windC);
    } else {
      snprintf(b, sizeof b, i == 0 && w.cloud[i] < 100 ? "%d%%" : "%d", w.cloud[i]);
      text(st.smallF, b, cx, y0 + 92, st.dim, 'm', st.sp);
    }
    if (w.rain[i] > 0.05f) {
      float h = min(w.rain[i], 2.5f) / 2.5f * 14;
      rect(cx - 5, y0 + 112 - h, 10, h, st.rain);
      snprintf(b, sizeof b, w.rain[i] < 10 ? "%.1f" : "%.0f", w.rain[i]);
      text(st.smallF, b, cx, y0 + 124, st.rain, 'm', st.sp);
    } else {
      rect(cx - 5, y0 + 111, 10, 1, st.bar0);
    }
  }
}

// "NIDA 14 KN G19 WSW" (empty if no weather yet)
void windText(char *b, size_t n, bool caps) {
  Wx w;
  copyWeather(w);
  static const char *DIRS[] = {"N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"};
  if (w.wind < 0) { b[0] = 0; return; }
  snprintf(b, n, "%s  %d km/h  G%d  %s", cfg.spotName.c_str(), lroundf(w.wind * 1.852f), lroundf(w.gust * 1.852f), DIRS[lroundf(w.dir / 22.5f) % 16]);
  if (caps) upper(b);
}

// The next days, big: day, icon, high, low, rain (y0 = 186).
void weatherWeek(const WxStyle &st, float x0, float y0) {
  Wx w;
  copyWeather(w);
  if (w.dn == 0) {
    char b[64];
    weatherStatus(b, sizeof b);
    text(st.smallF, b, 240, y0 + 70, st.dim, 'm', st.sp);
    return;
  }
  static const char *DAYS[] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
  float cw = 448.0f / w.dn;
  char b[16];
  for (int i = 0; i < w.dn; i++) {
    float cx = x0 + i * cw + cw / 2;
    text(st.hourF, DAYS[w.dwday[i]], cx, y0 + 38, st.dim, 'm', st.sp);
    wxIcon(wxKind(w.dcloud[i], w.drain[i] >= 1 ? 1 : 0, w.dhi[i] <= 1 ? 0 : 5, -1), cx, y0 + 60, 22, st.sun, st.cloud, st.rain, st.outline, st.bg);
    snprintf(b, sizeof b, "%d\xC2\xB0", w.dhi[i]);
    text(st.bigF, b, cx, y0 + 98, st.text, 'm');
    snprintf(b, sizeof b, "low %d\xC2\xB0", w.dlo[i]);
    text(st.smallF, b, cx, y0 + 112, st.dim, 'm', st.sp);
    bool windy = isWindy(w.dwind[i], w.dgust[i]), wet = w.drain[i] >= 0.1f;
    if (windy) {
      const IconMask &wm = ICONS[8][0][0];
      blendMask(wm.layer[0], wm.box, cx + 19, y0 + 46, w.dgust[i] >= STORMY_GUST ? st.stormC : st.windC);
    }
    if (wet && windy) wxAltNeeded = true;
    if (wet && !(windy && wxAlt)) {
      snprintf(b, sizeof b, w.drain[i] < 10 ? "%.1f mm" : "%.0f mm", w.drain[i]);
      text(st.smallF, b, cx, y0 + 125, st.rain, 'm', st.sp);
    } else if (windy) {
      snprintf(b, sizeof b, "g%d km/h", w.dgust[i]);
      if (textW(st.smallF, b) > cw - 4) snprintf(b, sizeof b, "g%d", w.dgust[i]);
      text(st.smallF, b, cx, y0 + 125, w.dgust[i] >= STORMY_GUST ? st.stormC : st.windC, 'm', st.sp);
    }
  }
}

void weatherStrip(const WxStyle &st, float x0, float y0) {
  wxAltNeeded = false;
  if (wxView == 1) weatherColumns(st, x0, y0);
  else if (wxView == 2) weatherWeek(st, x0, y0);
  else weatherBig(st, x0, y0);
}
