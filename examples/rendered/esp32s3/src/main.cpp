// Generated from a validated GPIO plan. Review WIRING.md before connecting hardware.
#include <Arduino.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
constexpr uint8_t pin_status_A = 47;
constexpr uint8_t pin_start_SIG = 21;
constexpr uint8_t pin_dial_SIG = 1;
constexpr uint8_t pin_temperature_DQ = 48;
constexpr uint8_t pin_screen_SDA = 8;
constexpr uint8_t pin_screen_SCL = 9;
OneWire ow_temperature(pin_temperature_DQ);
DallasTemperature sensor_temperature(&ow_temperature);
Adafruit_SSD1306 display_screen(128, 64, &Wire, -1);

void setup() {
  Serial.begin(115200);
  Wire.begin(pin_screen_SDA, pin_screen_SCL);
  ledcSetup(0, 5000, 8);
  ledcAttachPin(pin_status_A, 0);
  ledcWrite(0, 0);
  pinMode(pin_start_SIG, INPUT_PULLUP);
  pinMode(pin_dial_SIG, INPUT);
  sensor_temperature.begin();
  if (!display_screen.begin(SSD1306_SWITCHCAPVCC, 0x3c, true, false)) {
    Serial.println("OLED init failed: screen");
    while (true) { delay(1000); }
  }
  display_screen.clearDisplay();
  display_screen.setTextSize(1);
  display_screen.setTextColor(SSD1306_WHITE);
  display_screen.setCursor(0, 0);
  display_screen.println("GPIO Planner ready");
  display_screen.display();
  Serial.println("GPIO_MCP_READY");
}

void loop() {
  const bool phase = (millis() / 500) % 2;
  (void)phase;
  ledcWrite(0, phase ? 128 : 0);
  static unsigned long lastSample = 0;
  if (millis() - lastSample >= 500) {
    lastSample = millis();
    Serial.print("start=");
    Serial.println(digitalRead(pin_start_SIG));
    Serial.print("dial=");
    Serial.println(analogRead(pin_dial_SIG));
    sensor_temperature.requestTemperatures();
    Serial.print("temperature_C=");
    Serial.println(sensor_temperature.getTempCByIndex(0));
  }
  delay(10);
}
