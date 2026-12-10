// All themes share one layout (sized for readability) and differ in look:
// colours, fonts, graph style, a few effects, and the background art in
// sd_card/themes/<name>/*.raw (tools/make_themes_v3.py; panel rectangles match
// the coordinates below).
//
//   GIF frame 6,6 228x144 (GIF box 12,12 216x132) · band 6,150 228x30 (clock /
//   session) · air card 242,6 232x172 · strip 6,186 468x128
#pragma once

namespace v3 {
enum GStyle : uint8_t { LINE, AREA, BARS, DOTS, BLOCKS, HEAT, RBARS };
enum Fx : uint16_t {
  FX_CHROMA = 1,      // big numbers with a coloured offset copy (fx1 behind)
  FX_SHADOW = 2,      // big numbers with an offset tone shadow (fx1)
  FX_GRAD = 4,        // big numbers in a fx1 -> fx2 gradient
  FX_HEAT = 8,        // big numbers / temperature coloured by value
  FX_BLOCKDIG = 16,   // big numbers as pixel blocks (ascii)
  FX_DOTDIG = 32,     // big numbers as dot matrix (nothing)
  FX_STATUSLOW = 64,  // status at the prediction line instead of top right
  FX_NOWTILE = 128,   // weather: "now" column on a nowBg block
  FX_SEGMOUSE = 256,  // mouse battery as 10 segments
  FX_DOTMOUSE = 512,  // mouse battery as 10 dots
  FX_BIGTITLE = 1024, // air title in the val font, a bit lower (ds: clear of the bar art)
};

struct Look {
  uint16_t bg, text, dim, acc, acc2, warn, good, grid, fill, nowBg;
  const uint8_t *lab, *val, *mid, *b3, *b4;
  float sp;  // label letter spacing
  bool caps;
  GStyle cg, fg;
  float cgp, fgp;  // style parameter (bar width fraction, dot / block pitch)
  bool outline;    // hollow weather icons
  uint16_t sun, moon, cloud, rain;
  uint16_t fx, fx1, fx2;
  const char *co2Label, *st0, *st1, *st2, *wxLabel, *sessLabel, *mouseLabel;
  uint16_t tileCover;  // weather views 1 / 2: colour to cover the view-0 tiles of the art (0 = none)
  const uint8_t *clk;  // band clock font (nullptr = mid)
  float bandY;         // band baseline (0 = 175)
};
const Look *L = nullptr;

// ---------- small helpers ----------
char *buf() { static char r[8][32]; static int k = 0; k = (k + 1) % 8; return r[k]; }
const char *num(float v, const char *f) { if (isnan(v) || v < 0) return "--"; char *b = buf(); snprintf(b, 32, f, v); return b; }
const char *co2S() { return num(co2, "%.0f"); }
const char *fpsS() { char *b = buf(); snprintf(b, 32, "%.0f", min(gameFps, 999.0f)); return b; }
const char *luxS() { char *b = buf(); fmtLux(b, 32, " lx"); return b; }
const char *cs(const char *s) {  // label case
  char *b = buf();
  snprintf(b, 32, "%s", s);
  for (char *p = b; *p; p++) *p = L->caps ? toupper(*p) : *p;
  return b;
}
float lab(const char *s, float x, float y, uint16_t c = 0, char al = 'l') { return text(L->lab, cs(s), x, y, c ? c : L->dim, al, L->sp); }
float mouseFrac() { return mouseKnown() ? constrain(mouseBatt, 0, 100) / 100.0f : 0; }

uint16_t heatCol(float t) {
  static const uint8_t P[][3] = {{10, 4, 28}, {70, 14, 110}, {170, 30, 100}, {235, 90, 40}, {252, 190, 40}, {255, 250, 200}};
  t = constrain(t, 0.0f, 1.0f) * 5;
  int i = min((int)t, 4);
  float f = t - i;
  return rgb(P[i][0] + (P[i + 1][0] - P[i][0]) * f, P[i][1] + (P[i + 1][1] - P[i][1]) * f, P[i][2] + (P[i + 1][2] - P[i][2]) * f);
}

// 3x5 block digits (ascii) and the board's 5x7 dot digits (nothing).
const uint8_t BLK[10][5] = {{7, 5, 5, 5, 7}, {2, 6, 2, 2, 7}, {7, 1, 7, 4, 7}, {7, 1, 7, 1, 7}, {5, 5, 7, 1, 1},
                            {7, 4, 7, 1, 7}, {7, 4, 7, 5, 7}, {7, 1, 1, 1, 1}, {7, 5, 7, 5, 7}, {7, 5, 7, 1, 7}};
float blockText(const char *s, float x, float base, float px, uint16_t c, bool draw = true) {
  float y = base - 5 * px, x0 = x;
  for (; *s; s++) {
    if (draw && *s >= '0' && *s <= '9')
      for (int r = 0; r < 5; r++)
        for (int k = 0; k < 3; k++)
          if (BLK[*s - '0'][r] >> (2 - k) & 1) rect(x + k * px, y + r * px, px - 1.2f, px - 1.2f, c);
    if (draw && *s == '-') rect(x, y + 2 * px, 3 * px - 1.2f, px - 1.2f, c);
    x += 4 * px;
  }
  return x - x0 - px;
}

// Big number (CO2 or FPS) at baseline y, as wide as allowed: the 3-digit font,
// or the 4-digit one when it would not fit maxW. Returns the width.
float bigNum(const char *s, float x, float y, float maxW, uint16_t c) {
  if (L->fx & FX_BLOCKDIG) {
    float px = 11;
    while (px > 5 && blockText(s, x, y, px, c, false) > maxW) px -= 1;
    return blockText(s, x, y, px, c);
  }
  if (L->fx & FX_DOTDIG) {
    float p = 9;
    while (p > 4 && strlen(s) * 6 * p - p > maxW) p -= .5f;
    return dotText(s, x, y - 7 * p + p / 2, p, c);
  }
  const uint8_t *f = textW(L->b3, s) <= maxW ? L->b3 : L->b4;
  float w = textW(f, s);
  if (L->fx & FX_CHROMA) text(f, s, x + 3, y, L->fx1);
  if (L->fx & FX_SHADOW) text(f, s, x + 4, y + 4, L->fx1);
  if (L->fx & FX_GRAD) {
    const int N = 6;
    for (int k = 0; k < N; k++) {
      int x0 = lroundf(x + w * k / N) - OX, x1 = lroundf(x + w * (k + 1) / N) - OX;
      S_->setViewport(x0, 0, x1 - x0, S_->height(), false);
      text(f, s, x, y, mix565(L->fx1, L->fx2, (k + .5f) / N));
    }
    S_->resetViewport();
    return w;
  }
  text(f, s, x, y, c);
  return w;
}

void series(const float *v, int n, float x, float y, float w, float h, float lo, float hi, GStyle st, float p, float hotAt, bool hotBelow) {
  auto yy = [&](float val) { return ycl(val, lo, hi, y, h); };
  float px = w / n;
  for (int i = 0; i < n; i++) {
    if (isnan(v[i])) continue;
    float x0 = x + i * px, top = yy(v[i]);
    bool hot = hotBelow ? v[i] < hotAt : v[i] >= hotAt;
    uint16_t col = hot ? L->warn : L->acc;
    switch (st) {
      case LINE:
      case AREA:
        if (st == AREA) rect(x0, top, px + .5f, y + h - top, L->fill);
        if (i && !isnan(v[i - 1])) line(x0 - px, yy(v[i - 1]), x0, top, p, col);
        break;
      case BARS: rect(x0, top, max(1.0f, px * p), y + h - top, col); break;
      case RBARS: rrect(x0, top, max(2.0f, px * p), y + h - top + 2, px * p / 2, col); break;
      case HEAT: rect(x0, top, px + .3f, y + h - top, heatCol(.15f + p * (v[i] - lo) / (hi - lo))); break;
      case DOTS: {
        int lit = lroundf((y + h - top) / px);
        for (int j = 0; j < lit; j++) spot(x0 + px / 2, y + h - j * px - px / 2, px * (.22f + .2f * j / max(1, lit)), hot ? L->warn : L->text);
        break;
      }
      case BLOCKS: {
        int lit = lroundf((y + h - top) / p);
        for (int j = 0; j < lit; j++) rect(x0, y + h - (j + 1) * p + 1, px - 1.2f, p - 1, col);
        break;
      }
    }
  }
}
int pts(GStyle s, float w, float p) { return s == LINE || s == AREA || s == HEAT ? (int)w : s == BLOCKS ? (int)(w / 6) : s == DOTS ? (int)(w / p) : (int)(w / max(3.0f, p * 6)); }

// ---------- air card ----------
void air() {
  int lv = airLevel();
  const char *st = lv == 0 ? L->st0 : lv == 1 ? L->st1 : L->st2;
  uint16_t stC = lv ? L->warn : L->good;
  if (L->co2Label && (L->fx & FX_BIGTITLE)) text(L->val, cs(L->co2Label), 254, 37, L->dim, 'l', L->sp);
  else if (L->co2Label) lab(L->co2Label, 254, 26);
  if (!(L->fx & FX_STATUSLOW)) lab(st, 464, 26, stC, 'r');
  // right column: temperature, humidity, light; the big number gets the rest
  const char *tv = num(tempC, "%.1f\xC2\xB0" "C"), *hv = num(rh, "%.0f%% rh"), *lv2 = luxS();
  float vw = max(textW(L->val, tv), max(textW(L->val, hv), textW(L->val, lv2)));
  uint16_t tc = (L->fx & FX_HEAT) && !isnan(tempC) ? heatCol(.35f + (tempC - 10) / 25) : L->text;
  text(L->val, tv, 464, 52, tc, 'r');
  text(L->val, hv, 464, 76, L->text, 'r');
  text(L->val, lv2, 464, 100, L->dim, 'r');
  uint16_t nc = (L->fx & FX_HEAT) && !isnan(co2) ? heatCol(max(.55f, .45f + (co2 - 400) / 2000)) : L->text;
  bigNum(co2S(), 252, 98, 464 - vw - 12 - 252, nc);
  char b[40];
  if (airingText(b, sizeof b)) {  // window open: the airing line replaces status / prediction
    lab(b, 254, 120, L->acc2);
  } else {
    predictText(b, sizeof b);
    if (L->fx & FX_STATUSLOW) {
      lab(st, 254, 120, stC);
      lab(b, 464, 120, lv ? L->warn : L->acc2, 'r');
    } else {
      lab(b, 254, 120, lv ? L->warn : L->acc2);
    }
  }
  // graph as wide as the scale labels allow (they sit right-aligned at 464)
  float v[200];
  int n0 = pts(L->cg, 180, L->cgp);
  co2Series(v, n0);
  int lo, hi;
  co2Scale(v, n0, lo, hi);
  char sh[8], sl[8];
  snprintf(sh, sizeof sh, "%d", hi); snprintf(sl, sizeof sl, "%d", lo);
  float lw = max(textW(L->lab, sh, L->sp), textW(L->lab, sl, L->sp));
  float gw = 464 - 254 - lw - 8;
  int n = pts(L->cg, gw, L->cgp);
  co2Series(v, n);
  const float gy = 130, gh = 34;
  text(L->lab, sh, 464, gy + 9, L->dim, 'r', L->sp);
  text(L->lab, sl, 464, gy + gh, L->dim, 'r', L->sp);
  for (int k = 1; k < 6; k++)  // a faint line every hour (the graph spans 6 h)
    for (float yy = gy; yy < gy + gh; yy += 4) rect(254 + gw * k / 6 - 1, yy, 3, 2, L->grid);
  for (int g : {1200, 2000}) {
    if (g <= lo || g >= hi) continue;
    float yy = ycl(g, lo, hi, gy, gh);
    for (float xx = 254; xx < 254 + gw; xx += 6) rect(xx, yy, 3, 2, L->grid);
  }
  series(v, n, 254, gy, gw, gh, lo, hi, L->cg, L->cgp, VENT_PPM, false);
}

// ---------- band under the GIF: clock, or session time while gaming ----------
void band() {
  // Clock (or session timer) left / right and the date (or label) opposite, on one
  // baseline, sized so the digits are ~21 px tall in every theme and centred in the band.
  const uint8_t *cf = L->clk ? L->clk : (L->mid == f_bar_mid) ? f_bar_clk : L->mid;
  const float y = L->bandY ? L->bandY : 175;
  if (fpsGame) {
    lab(L->sessLabel, 16, y);
    char b[24];
    fmtSession(b, sizeof b, sessionNow());
    text(cf, b, 224, y, L->text, 'r');
    return;
  }
  struct tm t;
  char b[24];
  if (!getLocalTime(&t, 0)) { text(cf, "--:--", 16, y, L->text); return; }
  strftime(b, sizeof b, "%H:%M", &t);
  float w = text(cf, b, 16, y, L->text);
  // date as large as fits next to the clock: value font, else label font, else shorter
  strftime(b, sizeof b, "%a %d %b", &t);
  const char *d = cs(b);
  if (16 + w + 12 + textW(L->val, d) <= 224) { text(L->val, d, 224, y, L->dim, 'r'); return; }
  strftime(b, sizeof b, "%d %b", &t);
  d = cs(b);
  if (16 + w + 12 + textW(L->val, d) <= 224) { text(L->val, d, 224, y, L->dim, 'r'); return; }
  lab(b, 224, y, L->dim, 'r');
}
// ---------- strip: game ----------
void game() {
  lab("fps", 20, 206);
  uint16_t fc = (L->fx & FX_HEAT) ? heatCol(.5f + min(gameFps, 240.0f) / 480) : L->text;
  bigNum(fpsS(), 18, 266, 170, fc);
  lab("1% low", 20, 284);
  lab("0.1% low", 20, 304);
  for (int i = 0; i < 2; i++) {
    float v = i ? low01 : low1;
    text(L->val, num(v, "%.0f"), 168, 284 + 20 * i, v >= 0 && v < 30 ? L->warn : L->text, 'r');
  }
  const float gx = 206, gy = 204, gw = 146, gh = 84;
  int top = fpsTop();
  float y60 = ycl(60, 0, top, gy, gh);
  for (float xx = gx; xx < gx + gw; xx += 5) rect(xx, y60, 2, 1, L->grid);
  char b[32];
  snprintf(b, sizeof b, "%d", top);
  lab(b, gx - 4, gy + 9, 0, 'r');
  if (top > 60) lab("60", gx - 4, y60 + 4, 0, 'r');
  float v[160];
  int n = pts(L->fg, gw, L->fgp);
  fpsSeries(v, n);
  series(v, n, gx, gy, gw, gh, 0, top, L->fg, L->fgp, 60, true);
  int mn, mx;
  fpsMinMax(mn, mx);
  snprintf(b, sizeof b, "min %d  max %d", mn, mx);
  lab(b, gx + gw, 305, 0, 'r');
  // mouse
  lab(L->mouseLabel, 366, 206);
  bool mk = mouseKnown();
  if (mk) snprintf(b, sizeof b, "%d%%", mouseBatt); else snprintf(b, sizeof b, "--");
  text(L->mid, b, 366, 244, mk && mouseBatt <= 20 ? L->warn : L->text);
  uint16_t bc = mouseBatt <= 20 ? L->warn : L->acc;
  if (L->fx & FX_SEGMOUSE) {
    int lit = lroundf(mouseFrac() * 10);
    for (int k = 0; k < 10; k++) rect(366 + k * 10, 256, 7, 12, k < lit ? bc : L->grid);
  } else if (L->fx & FX_DOTMOUSE) {
    int lit = lroundf(mouseFrac() * 10);
    for (int k = 0; k < 10; k++) spot(370 + k * 10, 262, 3.4f, k < lit ? bc : L->grid);
  } else {
    rrect(366, 256, 98, 10, 0, L->grid);
    rrect(366, 256, 98 * mouseFrac(), 10, 0, bc);
  }
  if (mk && mouseChg) lab("charging", 464, 206, L->acc2, 'r');
  else if (mk && mouseBatt <= 20) lab("charge!", 464, 206, L->warn, 'r');
  // week heatmap: this calendar week, Monday..Sunday; today underlined, days still to come left dark; total below
  playShift(localDay());
  struct tm tn;
  int ci = getLocalTime(&tn, 0) ? (tn.tm_wday + 6) % 7 : 6;  // today's slot, Monday = 0
  int tot = 0;
  for (int k = 0; k < 7; k++) {
    float x0 = 366 + k * 14;
    if (k > ci) { rect(x0 + 5, 279, 2, 2, L->grid); continue; }  // still to come: a dot
    int m = playWeek.min[6 - (ci - k)];
    tot += m;
    float f = m ? max(.3f, min(1.f, m / 180.f)) : 0;  // full colour at 3 h
    rect(x0, 273, 12, 13, m ? mix565(L->grid, L->acc, f) : L->grid);
  }
  rect(366 + ci * 14, 288, 12, 2, L->acc2);
  lab("week", 366, 305);
  snprintf(b, sizeof b, tot >= 600 ? "%.0fh" : "%.1fh", tot / 60.f);
  lab(b, 464, 305, L->text, 'r');
}

// ---------- strip: weather ----------
// After a game: the session report card in place of the weather (playweek.h).
void sessionCard() {
  if (L->tileCover) rect(12, 209, 456, 101, L->tileCover);  // from 209: the art's tile tops start at 210
  const SessReport &r = report;
  char b[40], s[40];
  lab("last session", 20, 206);
  if (r.start) {
    struct tm a, e;
    localtime_r(&r.start, &a); localtime_r(&r.end, &e);
    snprintf(b, sizeof b, "%02d:%02d \xE2\x80\x93 %02d:%02d", a.tm_hour, a.tm_min, e.tm_hour, e.tm_min);
    lab(b, 462, 206, L->dim, 'r');
  }
  int tot = 0;
  for (int k = 0; k < 7; k++) tot += playWeek.min[k];
  float dc = r.co2b - r.co2a, dt = r.tb - r.ta;
  auto col = [&](int i, const char *val, uint16_t vc, const char *name, const char *sub) {
    float cx = 75 + i * 111;
    text(L->mid, val, cx, 258, vc, 'm');
    lab(name, cx, 278, 0, 'm');
    lab(sub, cx, 302, L->text, 'm');
  };
  snprintf(b, sizeof b, "%ld:%02ld", r.dur / 3600, r.dur / 60 % 60);
  snprintf(s, sizeof s, tot >= 600 ? "week %.0fh" : "week %.1fh", tot / 60.f);
  col(0, b, L->text, "played", s);
  if (isnan(r.fpsAvg)) snprintf(b, sizeof b, "--"); else snprintf(b, sizeof b, "%.0f", r.fpsAvg);
  if (isnan(r.low1Avg)) snprintf(s, sizeof s, "1%% low --"); else snprintf(s, sizeof s, "1%% low %.0f", r.low1Avg);
  col(1, b, L->acc, "avg fps", s);
  snprintf(b, sizeof b, "%d", r.dips);
  if (isnan(r.fpsMin)) snprintf(s, sizeof s, "worst --"); else snprintf(s, sizeof s, "worst %.0f", r.fpsMin);
  col(2, b, r.dips ? L->warn : L->good, "dips", s);
  if (isnan(dc)) snprintf(b, sizeof b, "--"); else snprintf(b, sizeof b, "%+.0f", dc);
  if (isnan(dt)) snprintf(s, sizeof s, "room --"); else snprintf(s, sizeof s, "room %+.1f\xC2\xB0", fabsf(dt) < .05f ? 0.f : dt);
  col(3, b, !isnan(dc) && dc > 300 ? L->warn : L->text, "co2 ppm", s);
}

void normal() {
  if (reportShowing()) { sessionCard(); return; }
  char w[64];
  windText(w, sizeof w, L->caps);
  if (!L->caps) for (char *p = w; *p; p++) *p = tolower(*p);
  static const char *VIEW[] = {"next hours", "today", "next days"};
  lab(wxView == 0 && L->wxLabel ? L->wxLabel : VIEW[wxView], 20, 206);
  lab(w, 462, 206, L->dim, 'r');
  WxStyle st = {L->lab, L->val, L->lab, L->text, L->dim, L->sun, L->cloud, L->rain, L->grid, L->nowBg, L->bg, L->outline, !(L->fx & FX_NOWTILE), L->sp, L->mid, L->acc2, L->warn};
  if (wxView != 0) {
    if (L->tileCover) rect(12, 212, 456, 98, L->tileCover);
    weatherStrip(st, 18, 186);
    return;
  }
  Wx x;
  copyWeather(x);
  if (!x.nn) {
    char b[64];
    weatherStatus(b, sizeof b);
    lab(b, 240, 262, 0, 'm');
    return;
  }
  char b[16];
  wxAltNeeded = false;
  for (int i = 0; i < x.nn; i++) {
    float cx = 48 + i * 77;
    if (i == 0 && (L->fx & FX_NOWTILE)) rect(cx - 36, 210, 72, 98, L->nowBg);
    if (i == 0) snprintf(b, sizeof b, "now"); else snprintf(b, sizeof b, "%02d:00", x.nhour[i]);
    lab(b, cx, 223, i == 0 ? L->acc2 : L->dim, 'm');
    wxIcon(wxKind(x.ncloud[i], x.nrain[i], x.ntemp[i], x.nrh[i] == 255 ? -1 : x.nrh[i]), cx, 244, 26, L->sun, L->cloud, L->rain, L->outline, 0, x.nnight[i], L->moon);
    snprintf(b, sizeof b, "%d\xC2\xB0", x.ntemp[i]);
    uint16_t tc = (L->fx & FX_HEAT) ? heatCol(.35f + x.ntemp[i] / 25.0f) : L->text;
    text(L->mid, b, cx, 289, tc, 'm');
    // windy hour: a gust badge on the picto, and the gust under the temperature (alternating with rain mm)
    bool windy = isWindy(x.nwind[i], x.ngust[i]), stormy = x.ngust[i] >= STORMY_GUST;
    if (windy) {
      const IconMask &wm = ICONS[8][0][0];
      blendMask(wm.layer[0], wm.box, cx + 19, 232, stormy ? L->warn : L->acc2);
    }
    uint16_t sc = L->dim;
    bool wet = x.nrain[i] > 0.05f;
    if (wet && windy) wxAltNeeded = true;
    if (wet && !(windy && wxAlt)) { snprintf(b, sizeof b, "%.1f mm", x.nrain[i]); sc = L->rain; }
    else if (windy) {
      snprintf(b, sizeof b, "g%d km/h", x.ngust[i]);
      if (textW(L->lab, cs(b), L->sp) > 72) snprintf(b, sizeof b, "g%d", x.ngust[i]);  // wide fonts: no unit
      sc = stormy ? L->warn : L->acc2;
    }
    else snprintf(b, sizeof b, "%d%%", x.ncloud[i]);
    lab(b, cx, 305, sc, 'm');
  }
}

// ---------- the looks ----------
#define F(fam) f_##fam##_lab, f_##fam##_val, f_##fam##_mid, f_##fam##_b3, f_##fam##_b4
#define C rgb
// bg, text, dim, acc, acc2, warn, good, grid, fill, nowBg | fonts | sp, caps | co2 graph, fps graph, params | outline, sun, moon, cloud, rain | fx | labels | tileCover
const Look DS = {C(9, 12, 15), C(228, 232, 234), C(130, 140, 148), C(170, 215, 250), C(222, 178, 92), C(240, 140, 40), C(170, 215, 250), C(60, 70, 78), 0, C(16, 74, 104),
                 F(jost), 1.0f, true, LINE, LINE, 1.2f, 1.2f, true, C(222, 178, 92), C(228, 232, 234), C(228, 232, 234), C(70, 160, 235),
                 FX_STATUSLOW | FX_NOWTILE | FX_BIGTITLE, 0, 0, "co2 ppm", "good air", "air out", "bad air", nullptr, "elapsed", "mouse", 0};
const Look DISCO = {C(14, 14, 14), C(245, 240, 228), C(170, 162, 146), C(92, 168, 232), C(232, 110, 50), C(226, 82, 110), C(110, 200, 120), C(90, 80, 60), 0, C(32, 32, 32),
                    f_de_lab, f_de_val, f_de_mid, f_de_b3, f_de_b4, 0, true, LINE, LINE, 1.3f, 1.3f, false, C(232, 196, 70), C(220, 212, 196), C(220, 212, 196), C(92, 168, 232),
                    FX_NOWTILE | FX_SEGMOUSE, 0, 0, "co2 \xC2\xB7 ppm", "fine", "stale", "foul", "shivers", "time spent", "morale \xC2\xB7 mouse", 0};
const Look NOTHING = {C(17, 17, 17), C(240, 240, 240), C(130, 130, 130), C(240, 240, 240), C(215, 25, 33), C(215, 25, 33), C(240, 240, 240), C(48, 48, 48), 0, C(215, 25, 33),
                      f_no_lab, f_no_val, f_no_mid, nullptr, nullptr, 1.0f, true, DOTS, DOTS, 4, 4, false, C(240, 240, 240), C(240, 240, 240), C(240, 240, 240), C(240, 240, 240),
                      FX_DOTDIG | FX_DOTMOUSE, 0, 0, "co2 / ppm", "ok", "air out", "bad", nullptr, "session", "mouse", 0};
const Look ACID = {C(5, 5, 7), C(235, 255, 200), C(130, 170, 70), C(200, 255, 0), C(255, 46, 136), C(255, 46, 136), C(200, 255, 0), C(50, 75, 10), C(30, 45, 8), 0,
                   F(orb), 1.5f, true, AREA, BARS, 1.3f, .5f, false, C(200, 255, 0), C(235, 255, 200), C(235, 255, 200), C(255, 46, 136),
                   FX_CHROMA | FX_SEGMOUSE, C(255, 46, 136), 0, "// air quality", "good", "air out", "bad", nullptr, "session", "mouse", 0};
const Look Y2K = {C(214, 226, 240), C(16, 28, 70), C(80, 96, 140), C(30, 100, 255), C(120, 80, 230), C(235, 60, 110), C(30, 160, 120), C(170, 188, 214), C(206, 200, 250), C(255, 255, 255),
                  F(orb), 1.2f, true, AREA, AREA, 1.4f, 1.3f, false, C(255, 180, 30), C(110, 120, 190), C(140, 160, 205), C(30, 100, 255),
                  FX_NOWTILE, 0, 0, "air / co2", "good", "air out", "bad", nullptr, "session", "mouse", C(244, 248, 254)};
const Look KDES = {C(255, 255, 255), C(70, 56, 60), C(170, 140, 145), C(255, 140, 175), C(110, 170, 240), C(240, 100, 100), C(60, 160, 120), C(240, 222, 218), 0, C(255, 236, 242),
                   F(nun), 0, false, RBARS, RBARS, .6f, .6f, false, C(255, 196, 90), C(150, 140, 210), C(190, 200, 225), C(140, 190, 255),
                   0, 0, 0, "today's air", "fresh", "stuffy", "air out!", nullptr, "playing", "mouse", C(255, 255, 255)};
const Look DREAM = {C(110, 80, 150), C(255, 250, 255), C(232, 218, 246), C(255, 250, 255), C(255, 226, 170), C(255, 160, 170), C(200, 255, 230), C(170, 140, 200), C(176, 140, 190), 0,
                    F(jost), 1.0f, false, AREA, AREA, 1.2f, 1.2f, false, C(255, 226, 170), C(255, 244, 226), C(255, 255, 255), C(200, 220, 255),
                    0, 0, 0, "the air tonight", "calm", "heavy", "stifling", nullptr, "drifting for", "mouse", 0};
const Look HALF = {C(246, 238, 220), C(24, 22, 26), C(100, 94, 84), C(24, 22, 26), C(226, 40, 120), C(226, 40, 120), C(24, 22, 26), C(200, 190, 170), 0, 0,
                   F(bar), 1.0f, true, DOTS, DOTS, 5, 5, true, C(255, 200, 0), C(24, 22, 26), C(24, 22, 26), C(0, 160, 220),
                   FX_SHADOW, C(240, 160, 190), 0, "co2 ppm", "air's good!", "open a window!", "get out!", nullptr, "time", "mouse", 0};
const Look BLOOM = {C(34, 14, 52), C(255, 244, 250), C(230, 180, 230), C(255, 90, 170), C(255, 170, 80), C(255, 120, 80), C(130, 240, 200), C(90, 40, 110), C(80, 24, 80), 0,
                    F(nun), 0, false, AREA, LINE, 1.6f, 1.5f, false, C(255, 160, 70), C(255, 230, 240), C(240, 200, 240), C(150, 170, 255),
                    FX_GRAD, C(255, 120, 190), C(255, 190, 90), "air", "lush", "wilting", "withered", nullptr, "in bloom for", "mouse", 0};
const Look SWISS = {C(250, 250, 247), C(12, 12, 12), C(130, 130, 130), C(12, 12, 12), C(226, 0, 18), C(226, 0, 18), C(12, 12, 12), C(220, 220, 216), 0, 0,
                    F(man), .6f, false, LINE, LINE, 1.0f, 1.0f, true, C(12, 12, 12), C(12, 12, 12), C(12, 12, 12), C(12, 12, 12),
                    0, 0, 0, "01  Carbon dioxide", "Good", "Ventilate", "Poor", "05  Weather", "Session", "Mouse", 0, nullptr, 179};
const Look SURR = {C(250, 242, 226), C(40, 42, 60), C(120, 110, 100), C(30, 120, 125), C(236, 110, 60), C(220, 70, 60), C(30, 120, 125), C(214, 198, 172), C(206, 222, 206), 0,
                   F(jost), 1.0f, false, AREA, AREA, 1.6f, 1.5f, false, C(236, 110, 60), C(40, 42, 60), C(170, 176, 190), C(30, 120, 125),
                   0, 0, 0, "co2 in the room", "clear", "hazy", "thick", nullptr, "session", "mouse", 0};
const Look THERM = {C(20, 8, 34), C(245, 240, 236), C(180, 150, 170), C(252, 190, 40), C(252, 220, 120), C(240, 70, 50), C(120, 200, 255), C(80, 40, 80), 0, 0,
                    F(mono), 1.0f, true, HEAT, HEAT, .85f, .55f, false, C(252, 200, 60), C(245, 240, 236), C(220, 200, 210), C(120, 180, 255),
                    FX_HEAT, 0, 0, "co2 ppm", "nominal", "elevated", "critical", nullptr, "session", "mouse bat", 0};
const Look VAPOR = {C(16, 4, 34), C(255, 240, 255), C(210, 160, 235), C(1, 236, 255), C(255, 113, 206), C(255, 113, 206), C(1, 236, 255), C(110, 50, 140), 0, 0,
                    F(vt), 0, true, BARS, BARS, .7f, .65f, false, C(255, 220, 120), C(255, 240, 255), C(220, 180, 240), C(1, 236, 255),
                    FX_CHROMA | FX_SEGMOUSE, C(1, 236, 255), 0, "c o 2   p p m", "c h i l l", "w i n d o w", "b a d", nullptr, "playtime", "mouse", 0};
const Look ASCII = {C(0, 4, 0), C(70, 255, 120), C(40, 160, 70), C(70, 255, 120), C(255, 200, 70), C(255, 200, 70), C(70, 255, 120), C(20, 70, 30), 0, 0,
                    F(mono), 0, false, BLOCKS, BLOCKS, 5, 5, true, C(255, 200, 70), C(70, 255, 120), C(70, 255, 120), C(70, 255, 120),
                    FX_BLOCKDIG, 0, 0, "> co2 --watch", "[ ok ]", "[warn]", "[fail]", "$ forecast", "uptime", "mouse", 0};
#undef F
#undef C

#define V3(fn, look) \
  void fn##_air() { L = &look; air(); } \
  void fn##_game() { L = &look; game(); } \
  void fn##_normal() { L = &look; normal(); } \
  void fn##_band() { L = &look; band(); }
V3(ds, DS) V3(disco, DISCO) V3(nothing, NOTHING) V3(acid, ACID) V3(y2k, Y2K) V3(kdes, KDES) V3(dream, DREAM) V3(half, HALF)
V3(bloom, BLOOM) V3(swiss, SWISS) V3(surr, SURR) V3(therm, THERM) V3(vapor, VAPOR) V3(ascii, ASCII)
}  // namespace v3
