// Generated from a validated GPIO plan. Review WIRING.md before connecting hardware.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_BME280.h>
#include <BH1750.h>
constexpr uint8_t pin_status_A = 17;
constexpr uint8_t pin_start_SIG = 16;
constexpr uint8_t pin_dial_SIG = 36;
constexpr uint8_t pin_climate_SDA = 21;
constexpr uint8_t pin_climate_SCL = 22;
constexpr uint8_t pin_light_SDA = 21;
constexpr uint8_t pin_light_SCL = 22;
Adafruit_BME280 sensor_climate;
BH1750 sensor_light;

void setup() {
  Serial.begin(115200);
  Wire.begin(pin_climate_SDA, pin_climate_SCL);
  ledcSetup(0, 5000, 8);
  ledcAttachPin(pin_status_A, 0);
  ledcWrite(0, 0);
  pinMode(pin_start_SIG, INPUT_PULLUP);
  pinMode(pin_dial_SIG, INPUT);
  if (!sensor_climate.begin(0x76, &Wire)) {
    Serial.println("Sensor init failed: climate");
    while (true) { delay(1000); }
  }
  if (!sensor_light.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, 0x23, &Wire)) {
    Serial.println("Sensor init failed: light");
    while (true) { delay(1000); }
  }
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
    Serial.print("climate_temperature_C=");
    Serial.println(sensor_climate.readTemperature());
    Serial.print("climate_humidity_pct=");
    Serial.println(sensor_climate.readHumidity());
    Serial.print("climate_pressure_Pa=");
    Serial.println(sensor_climate.readPressure());
    Serial.print("light_lux=");
    Serial.println(sensor_light.readLightLevel());
  }
  delay(10);
}
