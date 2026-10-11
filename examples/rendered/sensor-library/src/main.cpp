// Generated from a validated GPIO plan. Review WIRING.md before connecting hardware.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_AHTX0.h>
#include <Adafruit_BME280.h>
#include <Adafruit_BMP280.h>
#include <Adafruit_LIS3DH.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_SHT31.h>
#include <Adafruit_SHT4x.h>
#include <Adafruit_VEML7700.h>
#include <BH1750.h>
constexpr uint8_t pin_climate_SDA = 8;
constexpr uint8_t pin_climate_SCL = 9;
constexpr uint8_t pin_pressure_SDA = 8;
constexpr uint8_t pin_pressure_SCL = 9;
constexpr uint8_t pin_humidity_SDA = 8;
constexpr uint8_t pin_humidity_SCL = 9;
constexpr uint8_t pin_precision_SDA = 8;
constexpr uint8_t pin_precision_SCL = 9;
constexpr uint8_t pin_light_SDA = 8;
constexpr uint8_t pin_light_SCL = 9;
constexpr uint8_t pin_imu_SDA = 8;
constexpr uint8_t pin_imu_SCL = 9;
constexpr uint8_t pin_accel_SDA = 8;
constexpr uint8_t pin_accel_SCL = 9;
constexpr uint8_t pin_ambient_SDA = 8;
constexpr uint8_t pin_ambient_SCL = 9;
constexpr uint8_t pin_humidity2_SDA = 8;
constexpr uint8_t pin_humidity2_SCL = 9;
Adafruit_BME280 sensor_climate;
Adafruit_BMP280 sensor_pressure;
Adafruit_AHTX0 sensor_humidity;
Adafruit_SHT31 sensor_precision;
BH1750 sensor_light;
Adafruit_MPU6050 sensor_imu;
Adafruit_LIS3DH sensor_accel;
Adafruit_VEML7700 sensor_ambient;
Adafruit_SHT4x sensor_humidity2;

void setup() {
  Serial.begin(115200);
  Wire.begin(pin_climate_SDA, pin_climate_SCL);
  if (!sensor_climate.begin(0x76, &Wire)) {
    Serial.println("Sensor init failed: climate");
    while (true) { delay(1000); }
  }
  if (!sensor_pressure.begin(0x77)) {
    Serial.println("Sensor init failed: pressure");
    while (true) { delay(1000); }
  }
  if (!sensor_humidity.begin(&Wire)) {
    Serial.println("Sensor init failed: humidity");
    while (true) { delay(1000); }
  }
  if (!sensor_precision.begin(0x45)) {
    Serial.println("Sensor init failed: precision");
    while (true) { delay(1000); }
  }
  if (!sensor_light.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, 0x23, &Wire)) {
    Serial.println("Sensor init failed: light");
    while (true) { delay(1000); }
  }
  if (!sensor_imu.begin(0x68, &Wire)) {
    Serial.println("Sensor init failed: imu");
    while (true) { delay(1000); }
  }
  if (!sensor_accel.begin(0x18)) {
    Serial.println("Sensor init failed: accel");
    while (true) { delay(1000); }
  }
  if (!sensor_ambient.begin(&Wire)) {
    Serial.println("Sensor init failed: ambient");
    while (true) { delay(1000); }
  }
  if (!sensor_humidity2.begin(&Wire)) {
    Serial.println("Sensor init failed: humidity2");
    while (true) { delay(1000); }
  }
  sensor_humidity2.setHeater(SHT4X_NO_HEATER);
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
    Serial.print("pressure_temperature_C=");
    Serial.println(sensor_pressure.readTemperature());
    Serial.print("pressure_pressure_Pa=");
    Serial.println(sensor_pressure.readPressure());
    sensors_event_t humidity_humidity = {}, temp_humidity = {};
    if (!sensor_humidity.getEvent(&humidity_humidity, &temp_humidity)) { Serial.println("humidity_read_failed"); return; }
    Serial.print("humidity_temperature_C=");
    Serial.println(temp_humidity.temperature);
    Serial.print("humidity_humidity_pct=");
    Serial.println(humidity_humidity.relative_humidity);
    Serial.print("precision_temperature_C=");
    Serial.println(sensor_precision.readTemperature());
    Serial.print("precision_humidity_pct=");
    Serial.println(sensor_precision.readHumidity());
    Serial.print("light_lux=");
    Serial.println(sensor_light.readLightLevel());
    sensors_event_t accel_imu = {}, gyro_imu = {}, temp_imu = {};
    if (!sensor_imu.getEvent(&accel_imu, &gyro_imu, &temp_imu)) { Serial.println("imu_read_failed"); return; }
    Serial.print("imu_accel_x_m_s2=");
    Serial.println(accel_imu.acceleration.x);
    Serial.print("imu_accel_y_m_s2=");
    Serial.println(accel_imu.acceleration.y);
    Serial.print("imu_accel_z_m_s2=");
    Serial.println(accel_imu.acceleration.z);
    Serial.print("imu_gyro_x_rad_s=");
    Serial.println(gyro_imu.gyro.x);
    Serial.print("imu_gyro_y_rad_s=");
    Serial.println(gyro_imu.gyro.y);
    Serial.print("imu_gyro_z_rad_s=");
    Serial.println(gyro_imu.gyro.z);
    Serial.print("imu_temperature_C=");
    Serial.println(temp_imu.temperature);
    sensors_event_t accel_accel = {};
    if (!sensor_accel.getEvent(&accel_accel)) { Serial.println("accel_read_failed"); return; }
    Serial.print("accel_accel_x_m_s2=");
    Serial.println(accel_accel.acceleration.x);
    Serial.print("accel_accel_y_m_s2=");
    Serial.println(accel_accel.acceleration.y);
    Serial.print("accel_accel_z_m_s2=");
    Serial.println(accel_accel.acceleration.z);
    Serial.print("ambient_lux=");
    Serial.println(sensor_ambient.readLux());
    sensors_event_t humidity_humidity2 = {}, temp_humidity2 = {};
    if (!sensor_humidity2.getEvent(&humidity_humidity2, &temp_humidity2)) { Serial.println("humidity2_read_failed"); return; }
    Serial.print("humidity2_temperature_C=");
    Serial.println(temp_humidity2.temperature);
    Serial.print("humidity2_humidity_pct=");
    Serial.println(humidity_humidity2.relative_humidity);
  }
  delay(10);
}
