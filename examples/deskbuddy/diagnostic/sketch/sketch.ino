// Generated from a validated GPIO plan. Review WIRING.md before connecting hardware.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>
#include <Adafruit_BME280.h>
#include <BH1750.h>
constexpr uint8_t pin_face_SDA = 8;
constexpr uint8_t pin_face_SCL = 9;
constexpr uint8_t pin_climate_SDA = 8;
constexpr uint8_t pin_climate_SCL = 9;
constexpr uint8_t pin_light_SDA = 8;
constexpr uint8_t pin_light_SCL = 9;
constexpr uint8_t pin_pet_SIG = 21;
Adafruit_SSD1306 display_face(128, 64, &Wire, -1);
Adafruit_BME280 sensor_climate;
BH1750 sensor_light;

void setup() {
  Serial.begin(115200);
  Wire.begin(pin_face_SDA, pin_face_SCL);
  if (!display_face.begin(SSD1306_SWITCHCAPVCC, 0x3c, true, false)) {
    Serial.println("OLED init failed: face");
    while (true) { delay(1000); }
  }
  display_face.clearDisplay();
  display_face.setTextSize(1);
  display_face.setTextColor(SSD1306_WHITE);
  display_face.setCursor(0, 0);
  display_face.println("GPIO Planner ready");
  display_face.display();
  if (!sensor_climate.begin(0x76, &Wire)) {
    Serial.println("Sensor init failed: climate");
    while (true) { delay(1000); }
  }
  if (!sensor_light.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, 0x23, &Wire)) {
    Serial.println("Sensor init failed: light");
    while (true) { delay(1000); }
  }
  pinMode(pin_pet_SIG, INPUT_PULLUP);
  Serial.println("GPIO_MCP_READY");
}

void loop() {
  const bool phase = (millis() / 500) % 2;
  (void)phase;
  static unsigned long lastSample = 0;
  if (millis() - lastSample >= 500) {
    lastSample = millis();
    Serial.print("climate_temperature_C=");
    Serial.println(sensor_climate.readTemperature());
    Serial.print("climate_humidity_pct=");
    Serial.println(sensor_climate.readHumidity());
    Serial.print("climate_pressure_Pa=");
    Serial.println(sensor_climate.readPressure());
    Serial.print("light_lux=");
    Serial.println(sensor_light.readLightLevel());
    Serial.print("pet=");
    Serial.println(digitalRead(pin_pet_SIG));
  }
  delay(10);
}
