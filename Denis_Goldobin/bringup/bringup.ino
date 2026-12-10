// Milestone 1: bring-up test. Prints PSRAM/flash size, I2C scan, SCD30 info,
// then CO2 / T / RH / lux every 2 s over USB CDC.
// Board: esp32:esp32:esp32s3, PSRAM=opi, FlashSize=16M, CDCOnBoot=cdc
#include <Wire.h>
#include <SensirionI2cScd30.h>
#include <BH1750.h>

constexpr int SDA_PIN = 38;
constexpr int SCL_PIN = 39;
constexpr uint32_t I2C_HZ = 50000;  // SCD30 clock-stretches; stay <= 100 kHz

SensirionI2cScd30 scd30;
BH1750 bh1750(0x23);
bool haveScd30 = false, haveBh1750 = false;
void bringup();

void scanI2C() {
  Serial.println("I2C scan:");
  int found = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      Serial.printf("  0x%02X", a);
      if (a == 0x18) Serial.print("  ES8311 codec");
      if (a == 0x23) Serial.print("  BH1750");
      if (a == 0x38) Serial.print("  FT6336 touch");
      if (a == 0x61) Serial.print("  SCD30");
      Serial.println();
      found++;
    }
  }
  Serial.printf("  %d device(s)\n", found);
}

void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 5000) delay(10);
  delay(500);
  bringup();
}

// Also re-run on demand: send any character over serial.
void bringup() {
  Serial.println("\n=== ESP32-S3 bring-up ===");
  Serial.printf("Chip: %s rev %d, %d cores, %lu MHz\n", ESP.getChipModel(),
                ESP.getChipRevision(), ESP.getChipCores(), ESP.getCpuFreqMHz());
  Serial.printf("PSRAM: %lu bytes (%.2f MB), free %lu\n", ESP.getPsramSize(),
                ESP.getPsramSize() / 1048576.0, ESP.getFreePsram());
  Serial.printf("Flash: %lu bytes (%.0f MB)\n", ESP.getFlashChipSize(),
                ESP.getFlashChipSize() / 1048576.0);

  Wire.end();
  Wire.begin(SDA_PIN, SCL_PIN, I2C_HZ);
  Wire.setTimeOut(200);  // allow SCD30 clock stretching
  scanI2C();

  scd30.begin(Wire, SCD30_I2C_ADDR_61);
  scd30.stopPeriodicMeasurement();
  scd30.softReset();
  delay(2000);
  int8_t sn[48] = {0};
  uint8_t fwMaj = 0, fwMin = 0;
  int16_t e1 = scd30.readSerialNumber(sn, sizeof(sn));
  int16_t e2 = scd30.readFirmwareVersion(fwMaj, fwMin);
  haveScd30 = (e1 == 0 && e2 == 0);
  if (haveScd30) {
    Serial.printf("SCD30 serial: %s, firmware %u.%u\n", (char*)sn, fwMaj, fwMin);
    uint16_t v;
    if (scd30.getMeasurementInterval(v) == 0) Serial.printf("  interval %u s\n", v);
    if (scd30.getAltitudeCompensation(v) == 0) Serial.printf("  altitude %u m\n", v);
    if (scd30.getTemperatureOffset(v) == 0) Serial.printf("  T offset %.2f C\n", v / 100.0);
    if (scd30.getAutoCalibrationStatus(v) == 0) Serial.printf("  ASC %s\n", v ? "on" : "off");
    scd30.startPeriodicMeasurement(0);
  } else {
    Serial.printf("SCD30 not responding (err %d / %d)\n", e1, e2);
  }

  haveBh1750 = bh1750.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, 0x23, &Wire);
  Serial.printf("BH1750: %s\n", haveBh1750 ? "ok" : "not found");
  Serial.println("--- readings every 2 s ---");
}

void loop() {
  if (Serial.available()) {
    while (Serial.available()) Serial.read();
    bringup();
  }
  static uint32_t last = 0;
  if (millis() - last < 2000) return;
  last = millis();

  float co2 = NAN, t = NAN, rh = NAN, lux = NAN;
  if (haveScd30) {
    uint16_t ready = 0;
    if (scd30.getDataReady(ready) == 0 && ready) scd30.readMeasurementData(co2, t, rh);
  }
  if (haveBh1750) lux = bh1750.readLightLevel();

  if (isnan(co2))
    Serial.print("CO2:   (waiting)");
  else
    Serial.printf("CO2: %6.0f ppm  T: %5.2f C  RH: %5.1f %%", co2, t, rh);
  Serial.printf("  Lux: %.1f\n", lux);
}
