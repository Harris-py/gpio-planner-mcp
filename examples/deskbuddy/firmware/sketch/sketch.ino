// Desk Buddy v1. GPIOs and addresses come from the GPIO Planner MCP plan.
// Reference board: ESP32-S3-DevKitC-1 v1.1 / WROOM-1-N8R8.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Adafruit_BME280.h>
#include <BH1750.h>
#include <math.h>

constexpr uint8_t SDA_PIN = 8;
constexpr uint8_t SCL_PIN = 9;
constexpr uint8_t BUTTON_PIN = 21;
constexpr uint8_t OLED_ADDRESS = 0x3C;
constexpr uint8_t BME_ADDRESS = 0x76;
constexpr uint8_t LIGHT_ADDRESS = 0x23;
constexpr uint32_t DEBOUNCE_MS = 35;
constexpr uint32_t LONG_PRESS_MS = 850;
constexpr uint32_t QUIET_MS = 90000;
constexpr uint32_t WAKE_MS = 6000;
constexpr float DARK_LUX = 10.0f;

Adafruit_SSD1306 display(128, 64, &Wire, -1, 400000UL, 100000UL);
Adafruit_BME280 climate;
BH1750 light;

bool climateReady = false, lightReady = false;
float temperatureC = NAN, humidity = NAN, lux = NAN;
bool rawPressed = false, stablePressed = false, longHandled = false;
bool wakeOnlyPress = false, infoScreen = false, wasDim = false;
uint8_t mood = 0;
uint32_t rawChanged = 0, pressedAt = 0, lastInteraction = 0;
uint32_t lastSensor = 0, lastFrame = 0, lastSerial = 0;

bool dimmed(uint32_t now) {
  if (now - lastInteraction < WAKE_MS) return false;
  return (isfinite(lux) && lux < DARK_LUX) || now - lastInteraction >= QUIET_MS;
}

void updateButton(uint32_t now) {
  const bool pressed = digitalRead(BUTTON_PIN) == LOW;
  if (pressed != rawPressed) { rawPressed = pressed; rawChanged = now; }
  if (rawPressed != stablePressed && now - rawChanged >= DEBOUNCE_MS) {
    stablePressed = rawPressed;
    if (stablePressed) {
      wakeOnlyPress = dimmed(now);
      lastInteraction = now;
      pressedAt = now;
      longHandled = false;
    } else {
      if (!longHandled && !wakeOnlyPress) mood = (mood + 1) % 3;
      lastInteraction = now;
    }
  }
  if (stablePressed && !longHandled && now - pressedAt >= LONG_PRESS_MS) {
    infoScreen = !infoScreen;
    longHandled = true;
    lastInteraction = now;
  }
}

void readSensors(uint32_t now) {
  if (now - lastSensor < 1000) return;
  lastSensor = now;
  if (climateReady) {
    temperatureC = climate.readTemperature();
    humidity = climate.readHumidity();
    if (!isfinite(temperatureC) || temperatureC < -40 || temperatureC > 85)
      temperatureC = NAN;
    if (!isfinite(humidity) || humidity < 0 || humidity > 100) humidity = NAN;
  }
  if (lightReady) {
    const float value = light.readLightLevel();
    lux = isfinite(value) && value >= 0 ? value : NAN;
  }
}

void printValue(float value, uint8_t decimals) {
  if (isfinite(value)) display.print(value, decimals);
  else display.print("--");
}

void drawInformation() {
  display.setTextSize(1);
  display.setCursor(0, 0); display.print("DESK BUDDY");
  display.setCursor(0, 16); display.print("Temp: ");
  printValue(temperatureC, 1); display.print(" C");
  display.setCursor(0, 28); display.print("RH:   ");
  printValue(humidity, 0); display.print(" %");
  display.setCursor(0, 40); display.print("Light:");
  printValue(lux, 0); display.print(" lx");
  display.setCursor(0, 56); display.print("Hold: back to face");
}

void drawFace(uint32_t now, bool sleepy) {
  const bool blink = now % 4200 >= 4030;
  const int look = int((now / 1800) % 3) * 4 - 4;
  for (int eye = 0; eye < 2; ++eye) {
    const int x = eye == 0 ? 24 : 80;
    const int y = mood == 2 && eye == 1 ? 15 : 20;
    if (blink) {
      display.fillRoundRect(x, 28, 24, 3, 1, SSD1306_WHITE);
    } else {
      const int height = sleepy ? 9 : (mood == 2 && eye == 1 ? 25 : 20);
      display.fillRoundRect(x, sleepy ? 26 : y, 24, height, 6, SSD1306_WHITE);
      display.fillCircle(x + 12 + look, sleepy ? 30 : y + height / 2, 3,
                         SSD1306_BLACK);
    }
  }
  if (sleepy) {
    display.drawLine(57, 48, 70, 48, SSD1306_WHITE);
    display.setCursor(112, 5); display.print("z");
  } else if (mood == 1) {
    display.drawLine(54, 45, 60, 50, SSD1306_WHITE);
    display.drawLine(60, 50, 68, 50, SSD1306_WHITE);
    display.drawLine(68, 50, 74, 45, SSD1306_WHITE);
  } else if (mood == 2) {
    display.drawCircle(64, 49, 3, SSD1306_WHITE);
  } else {
    display.drawLine(58, 48, 70, 48, SSD1306_WHITE);
  }
  if (!climateReady || !lightReady || !isfinite(temperatureC) || !isfinite(lux)) {
    display.setCursor(0, 56); display.print("Hold: sensor status");
  }
}

void scanBus() {
  Serial.print("I2C devices:");
  for (uint8_t address = 1; address < 127; ++address) {
    Wire.beginTransmission(address);
    if (Wire.endTransmission() == 0) Serial.printf(" 0x%02X", address);
  }
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(100000);
  Wire.setTimeOut(50);
  Serial.println("Desk Buddy: S3 v1.1 N8R8 / SDA8 SCL9 button21");
  scanBus();
  Wire.beginTransmission(OLED_ADDRESS);
  const bool oledResponds = Wire.endTransmission() == 0;
  if (!oledResponds || !display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS, true, false)) {
    Serial.println("OLED missing / allocation failed. Check 3.3V, address and wiring.");
    while (true) delay(1000);
  }
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.clearDisplay();
  display.setCursor(10, 24); display.print("Hello, desk buddy!");
  display.display();
  climateReady = climate.begin(BME_ADDRESS, &Wire);
  lightReady = light.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, LIGHT_ADDRESS, &Wire);
  Serial.printf("BME280: %s / BH1750: %s\n", climateReady ? "OK" : "MISSING",
                lightReady ? "OK" : "MISSING");
  // One-shot initialization: reconnect missing sensors with power off, then restart.
  lastInteraction = millis();
}

void loop() {
  const uint32_t now = millis();
  updateButton(now);
  readSensors(now);
  if (now - lastFrame >= 50) {
    lastFrame = now;
    const bool dim = dimmed(now);
    if (dim != wasDim) {
      display.ssd1306_command(SSD1306_SETCONTRAST);
      display.ssd1306_command(dim ? 20 : 180);
      wasDim = dim;
    }
    display.clearDisplay();
    if (infoScreen) drawInformation(); else drawFace(now, dim);
    display.display();
  }
  if (now - lastSerial >= 2000) {
    lastSerial = now;
    Serial.printf("Temp=%.1f C RH=%.0f %% light=%.0f lx button=%d mood=%u\n",
                  temperatureC, humidity, lux, stablePressed, mood);
  }
  delay(1);  // Yield to the ESP32 scheduler; timers and debounce use elapsed time.
}
