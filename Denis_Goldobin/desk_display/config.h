// Settings from /config.txt on the SD card (key = value lines, # comments).
// Template: copy sd_card/config.example.txt to the SD card as config.txt.
#pragma once

struct Config {
  String ssid, pass;
  String spot;            // Windguru spot id (the number in the spot's URL)
  String model = "3";     // Windguru model id; 3 = GFS
  String spotName = "";   // shown next to the wind
  String tz = "EET-2EEST,M3.5.0/3,M10.5.0/4";  // Vilnius
  float lat = 54.69, lon = 25.28;  // for sunrise / sunset (night icons); default Vilnius
} cfg;

void loadConfig() {
  File f = SD_MMC.open("/config.txt");
  if (!f) { Serial.println("config: no /config.txt (no WiFi, no weather)"); return; }
  while (f.available()) {
    String l = f.readStringUntil('\n');
    l.trim();
    int e = l.indexOf('=');
    if (!l.length() || l[0] == '#' || e < 0) continue;
    String k = l.substring(0, e), v = l.substring(e + 1);
    k.trim(); v.trim();
    if (k == "wifi_ssid") cfg.ssid = v;
    else if (k == "wifi_password") cfg.pass = v;
    else if (k == "windguru_spot") cfg.spot = v;
    else if (k == "windguru_model") cfg.model = v;
    else if (k == "spot_name") cfg.spotName = v;
    else if (k == "timezone") cfg.tz = v;
    else if (k == "latitude") cfg.lat = v.toFloat();
    else if (k == "longitude") cfg.lon = v.toFloat();
  }
  Serial.printf("config: wifi \"%s\", windguru spot %s model %s\n", cfg.ssid.c_str(), cfg.spot.c_str(), cfg.model.c_str());
}
