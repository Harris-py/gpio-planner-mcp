// Generated from a validated GPIO plan. Review WIRING.md before connecting hardware.
#include <Arduino.h>
#include <OneWire.h>
#include <DallasTemperature.h>
constexpr uint8_t pin_status_A = 35;
constexpr uint8_t pin_start_SIG = 21;
constexpr uint8_t pin_dial_SIG = 1;
constexpr uint8_t pin_temperature_DQ = 36;
OneWire ow_temperature(pin_temperature_DQ);
DallasTemperature sensor_temperature(&ow_temperature);

void setup() {
  Serial.begin(115200);
  ledcSetup(0, 5000, 8);
  ledcAttachPin(pin_status_A, 0);
  ledcWrite(0, 0);
  pinMode(pin_start_SIG, INPUT_PULLUP);
  pinMode(pin_dial_SIG, INPUT);
  sensor_temperature.begin();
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
