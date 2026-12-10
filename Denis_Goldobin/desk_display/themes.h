// Theme table, backgrounds and the three screen regions of the themed layout:
//   GIF box     12,12 216x160 (inside the region 0,0 240x184)
//   air card    240,0 240x184  (airSpr)
//   strip       0,184 480x136  (stripSpr): game stats while a game runs, else weather
// Backgrounds come from /themes/<name>/game.raw and normal.raw on the SD card
// (480x320 big-endian RGB565, made by tools/make_themes.py); without them a
// plain colour is used.
#pragma once

struct Theme {
  const char *name;
  void (*air)();
  void (*game)();
  void (*normal)();
  void (*band)();     // clock / session under the GIF
  uint16_t bg;
  int gx, gy, gw, gh;  // where the GIF goes (x, y multiples of 4)
};

#define T3(nm, fn, look, x, y, w, h) {nm, v3::fn##_air, v3::fn##_game, v3::fn##_normal, v3::fn##_band, v3::look.bg, x, y, w, h}
const Theme THEMES[] = {
  T3("ds", ds, DS, 12, 12, 216, 132),
  T3("disco", disco, DISCO, 12, 12, 216, 132),
  T3("nothing", nothing, NOTHING, 12, 12, 216, 132),
  T3("acidwave", acid, ACID, 12, 12, 216, 132),
  T3("y2k", y2k, Y2K, 12, 12, 216, 132),
  T3("kdesign", kdes, KDES, 12, 12, 216, 132),
  T3("dreamscape", dream, DREAM, 12, 12, 216, 132),
  T3("halftone", half, HALF, 12, 12, 216, 132),
  T3("hyperbloom", bloom, BLOOM, 12, 12, 216, 132),
  T3("swiss", swiss, SWISS, 12, 12, 216, 132),
  T3("surreal", surr, SURR, 12, 12, 216, 132),
  T3("thermal", therm, THERM, 12, 12, 216, 132),
  T3("vaporwave", vapor, VAPOR, 12, 24, 216, 120),
  T3("ascii", ascii, ASCII, 16, 24, 208, 120),
};constexpr int THEME_COUNT = sizeof(THEMES) / sizeof(THEMES[0]);
constexpr int AIR_X = 240, AIR_Y = 0, AIR_W = 240, AIR_H = 184, STRIP_X = 0, STRIP_Y = 184, STRIP_W = 480, STRIP_H = 136;
int GIF_BX = 12, GIF_BY = 12, GIF_BW = 216, GIF_BH = 160;  // set from the theme

int themeIdx = 0;
bool setGifBox();
uint16_t *bgImg[2] = {};  // [0] game, [1] normal; nullptr = plain colour
TFT_eSprite airSpr(&tftBase), stripSpr(&tftBase), bandSpr(&tftBase);
constexpr int BAND_X = 0, BAND_Y = 148, BAND_W = 240, BAND_H = 36;
uint16_t *surround = nullptr;  // scratch for background pieces around the GIF
Preferences prefs;

void loadThemeBg() {
  for (int m = 0; m < 2; m++) {
    char path[48];
    snprintf(path, sizeof path, "/themes/%s/%s.raw", THEMES[themeIdx].name, m ? "normal" : "game");
    if (!bgImg[m]) bgImg[m] = (uint16_t *)ps_malloc(SCREEN_W * SCREEN_H * 2);
    File f = haveSd ? SD_MMC.open(path) : File();
    bool ok = f && bgImg[m] && f.read((uint8_t *)bgImg[m], SCREEN_W * SCREEN_H * 2) == SCREEN_W * SCREEN_H * 2;
    if (!ok) {
      Serial.printf("theme: %s missing, plain background\n", path);
      free(bgImg[m]); bgImg[m] = nullptr;
    }
  }
  Serial.printf("theme: %s\n", THEMES[themeIdx].name);
}

// Copy a region of the current background into a sprite (both big-endian).
void bgToSprite(TFT_eSprite &s, int x0, int y0, int w, int h) {
  uint16_t *bg = bgImg[fpsGame ? 0 : 1];
  if (!bg) { s.fillSprite(THEMES[themeIdx].bg); return; }
  uint16_t *dst = (uint16_t *)s.getPointer();
  for (int y = 0; y < h; y++) memcpy(dst + y * w, bg + (y0 + y) * SCREEN_W + x0, w * 2);
}

bool themed() { return gifOpen && splitMode; }

void drawAir() {
  if (!themed()) return;
  bgToSprite(airSpr, AIR_X, AIR_Y, AIR_W, AIR_H);
  target(airSpr, AIR_X, AIR_Y);
  THEMES[themeIdx].air();
  pushRotated(AIR_X, AIR_Y, AIR_W, AIR_H, (uint16_t *)airSpr.getPointer());
}

void drawBand() {
  if (!themed()) return;
  bgToSprite(bandSpr, BAND_X, BAND_Y, BAND_W, BAND_H);
  target(bandSpr, BAND_X, BAND_Y);
  THEMES[themeIdx].band();
  pushRotated(BAND_X, BAND_Y, BAND_W, BAND_H, (uint16_t *)bandSpr.getPointer());
}

void drawStrip() {
  if (!themed()) return;
  bgToSprite(stripSpr, STRIP_X, STRIP_Y, STRIP_W, STRIP_H);
  target(stripSpr, STRIP_X, STRIP_Y);
  if (fpsGame) THEMES[themeIdx].game(); else THEMES[themeIdx].normal();
  pushRotated(STRIP_X, STRIP_Y, STRIP_W, STRIP_H, (uint16_t *)stripSpr.getPointer());
  drawBand();  // the clock / session under the GIF changes with the strip
}

// Push a background rectangle (4-px aligned) straight to the panel.
void pushBg(int x, int y, int w, int h) {
  if (w <= 0 || h <= 0) return;
  uint16_t *bg = bgImg[fpsGame ? 0 : 1];
  uint16_t fill = THEMES[themeIdx].bg >> 8 | THEMES[themeIdx].bg << 8;  // big-endian
  for (int r = 0; r < h; r++)
    for (int c = 0; c < w; c++) surround[r * w + c] = bg ? bg[(y + r) * SCREEN_W + x + c] : fill;
  pushRotated(x, y, w, h, surround);
}

// Background around the GIF (four bands, the GIF itself is left alone), then
// the two panels.
void drawLayout() {
  if (!themed()) return;
  pushBg(0, 0, AIR_X, gifY);
  pushBg(0, gifY + outH, AIR_X, AIR_H - gifY - outH);
  pushBg(0, gifY, gifX, outH);
  pushBg(gifX + outW, gifY, AIR_X - gifX - outW, outH);
  drawAir();
  drawStrip();
}

void initThemes() {
  prefs.begin("desk", false);
  themeIdx = prefs.getUChar("theme", 0) % THEME_COUNT;
  airSpr.setColorDepth(16); airSpr.createSprite(AIR_W, AIR_H);
  stripSpr.setColorDepth(16); stripSpr.createSprite(STRIP_W, STRIP_H);
  bandSpr.setColorDepth(16); bandSpr.createSprite(BAND_W, BAND_H);
  surround = (uint16_t *)ps_calloc(AIR_X * AIR_H, 2);
  loadThemeBg();
  setGifBox();
}

void showFile(int step);
bool setGifBox() {  // true if the GIF box moved (the GIF must be laid out again)
  const Theme &t = THEMES[themeIdx];
  bool moved = t.gx != GIF_BX || t.gy != GIF_BY || t.gw != GIF_BW || t.gh != GIF_BH;
  GIF_BX = t.gx; GIF_BY = t.gy; GIF_BW = t.gw; GIF_BH = t.gh;
  return moved;
}

void nextTheme() {
  themeIdx = (themeIdx + 1) % THEME_COUNT;
  prefs.putUChar("theme", themeIdx);
  loadThemeBg();
  if (setGifBox() && themed()) showFile(0); else drawLayout();
}
