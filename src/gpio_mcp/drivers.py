"""Fixed, reviewed Arduino sensor templates. Catalog text is never executable code."""

from dataclasses import dataclass


@dataclass(frozen=True)
class I2CDriver:
    header: str
    cpp_type: str
    dependency: str
    begin: str
    prepare: tuple[str, ...]
    readings: tuple[tuple[str, str], ...]
    needs_unified_sensor: bool = False


DRIVERS = {
    "bme280": I2CDriver(
        "Adafruit_BME280.h",
        "Adafruit_BME280",
        "adafruit/Adafruit BME280 Library@2.2.4",
        "sensor_{id}.begin({address}, &Wire)",
        (),
        (
            ("temperature_C", "sensor_{id}.readTemperature()"),
            ("humidity_pct", "sensor_{id}.readHumidity()"),
            ("pressure_Pa", "sensor_{id}.readPressure()"),
        ),
        True,
    ),
    "bmp280": I2CDriver(
        "Adafruit_BMP280.h",
        "Adafruit_BMP280",
        "adafruit/Adafruit BMP280 Library@2.6.8",
        "sensor_{id}.begin({address})",
        (),
        (("temperature_C", "sensor_{id}.readTemperature()"), ("pressure_Pa", "sensor_{id}.readPressure()")),
        True,
    ),
    "aht20": I2CDriver(
        "Adafruit_AHTX0.h",
        "Adafruit_AHTX0",
        "adafruit/Adafruit AHTX0@2.0.5",
        "sensor_{id}.begin(&Wire)",
        (
            "sensors_event_t humidity_{id} = {}, temp_{id} = {};",
            "if (!sensor_{id}.getEvent(&humidity_{id}, &temp_{id})) { "
            'Serial.println("{id}_read_failed"); return; }',
        ),
        (("temperature_C", "temp_{id}.temperature"), ("humidity_pct", "humidity_{id}.relative_humidity")),
        True,
    ),
    "sht31": I2CDriver(
        "Adafruit_SHT31.h",
        "Adafruit_SHT31",
        "adafruit/Adafruit SHT31 Library@2.2.2",
        "sensor_{id}.begin({address})",
        (),
        (("temperature_C", "sensor_{id}.readTemperature()"), ("humidity_pct", "sensor_{id}.readHumidity()")),
    ),
    "bh1750": I2CDriver(
        "BH1750.h",
        "BH1750",
        "claws/BH1750@1.3.0",
        "sensor_{id}.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, {address}, &Wire)",
        (),
        (("lux", "sensor_{id}.readLightLevel()"),),
    ),
    "mpu6050": I2CDriver(
        "Adafruit_MPU6050.h",
        "Adafruit_MPU6050",
        "adafruit/Adafruit MPU6050@2.2.6",
        "sensor_{id}.begin({address}, &Wire)",
        (
            "sensors_event_t accel_{id} = {}, gyro_{id} = {}, temp_{id} = {};",
            "if (!sensor_{id}.getEvent(&accel_{id}, &gyro_{id}, &temp_{id})) { "
            'Serial.println("{id}_read_failed"); return; }',
        ),
        (
            ("accel_x_m_s2", "accel_{id}.acceleration.x"),
            ("accel_y_m_s2", "accel_{id}.acceleration.y"),
            ("accel_z_m_s2", "accel_{id}.acceleration.z"),
            ("gyro_x_rad_s", "gyro_{id}.gyro.x"),
            ("gyro_y_rad_s", "gyro_{id}.gyro.y"),
            ("gyro_z_rad_s", "gyro_{id}.gyro.z"),
            ("temperature_C", "temp_{id}.temperature"),
        ),
        True,
    ),
    "lis3dh": I2CDriver(
        "Adafruit_LIS3DH.h",
        "Adafruit_LIS3DH",
        "adafruit/Adafruit LIS3DH@1.3.0",
        "sensor_{id}.begin({address})",
        (
            "sensors_event_t accel_{id} = {};",
            'if (!sensor_{id}.getEvent(&accel_{id})) { Serial.println("{id}_read_failed"); return; }',
        ),
        (
            ("accel_x_m_s2", "accel_{id}.acceleration.x"),
            ("accel_y_m_s2", "accel_{id}.acceleration.y"),
            ("accel_z_m_s2", "accel_{id}.acceleration.z"),
        ),
        True,
    ),
    "veml7700": I2CDriver(
        "Adafruit_VEML7700.h",
        "Adafruit_VEML7700",
        "adafruit/Adafruit VEML7700 Library@2.1.6",
        "sensor_{id}.begin(&Wire)",
        (),
        (("lux", "sensor_{id}.readLux()"),),
    ),
    "sht40": I2CDriver(
        "Adafruit_SHT4x.h",
        "Adafruit_SHT4x",
        "adafruit/Adafruit SHT4x Library@1.0.5",
        "sensor_{id}.begin(&Wire)",
        (
            "sensors_event_t humidity_{id} = {}, temp_{id} = {};",
            "if (!sensor_{id}.getEvent(&humidity_{id}, &temp_{id})) { "
            'Serial.println("{id}_read_failed"); return; }',
        ),
        (("temperature_C", "temp_{id}.temperature"), ("humidity_pct", "humidity_{id}.relative_humidity")),
        True,
    ),
}


def substitute(template, component):
    return template.replace("{id}", component.id).replace("{address}", hex(component.address))
