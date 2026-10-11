# Wiring review: Espressif ESP32-S3-DevKitC-1 v1.1 / ESP32-S3-WROOM-1-N8R8

Generated firmware is a component exercise scaffold:
LEDs blink/dim, inputs print, DS18B20 temperatures print, and OLEDs show a ready message.
Power the board through USB. Disconnect power while assembling. Common ground is required.

| Signal | Physical board pin |
| --- | --- |
| climate.SDA | 8 |
| climate.SCL | 9 |
| pressure.SDA | 8 |
| pressure.SCL | 9 |
| humidity.SDA | 8 |
| humidity.SCL | 9 |
| precision.SDA | 8 |
| precision.SCL | 9 |
| light.SDA | 8 |
| light.SCL | 9 |
| imu.SDA | 8 |
| imu.SCL | 9 |
| accel.SDA | 8 |
| accel.SCL | 9 |
| ambient.SDA | 8 |
| ambient.SCL | 9 |
| humidity2.SDA | 8 |
| humidity2.SCL | 9 |

## Parts and assembly
- climate: Bosch BME280 qualified 3.3V I2C module; address 0x76. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- pressure: Bosch BMP280 qualified 3.3V I2C module; address 0x77. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- humidity: Aosong AHT20 qualified 3.3V I2C module; address 0x38. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- precision: Sensirion SHT31 qualified 3.3V I2C module; address 0x45. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- light: ROHM BH1750FVI qualified 3.3V I2C module; address 0x23. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- imu: TDK InvenSense MPU-6050 qualified 3.3V I2C module; address 0x68. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- accel: ST LIS3DH qualified 3.3V I2C module; address 0x18. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- ambient: Vishay VEML7700 qualified 3.3V I2C module; address 0x10. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- humidity2: Sensirion SHT40 qualified 3.3V I2C module; address 0x44. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- I2C: one 4.7k pull-up from SDA to 3.3V and one from SCL to 3.3V for the shared bus.
  This profile assumes no onboard pull-ups. Do not add parallel resistors without reviewing the bus.

## Checks and assumptions
- Board powered by USB; all components share ground.
- Power budgets are conservative MVP policies, not a complete electrical sign-off.
- Review exact module, PCB revision, component profile assumptions and actual wiring.
- This profile is not interchangeable with v1.0, N8 without PSRAM, or WROOM-2.
- GPIO22-34 are absent from these headers. ADC allocation is restricted to ADC1.
- USB19/20 and JTAG39-42 are reserved by default; strapping/memory pins never override.
- PlatformIO base board is N8: explicit qio_opi overrides configure N8R8.
- climate: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- climate: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- climate: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- climate: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- climate: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- pressure: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- pressure: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- pressure: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- pressure: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- pressure: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- humidity: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- humidity: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- humidity: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- humidity: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- humidity: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- precision: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- precision: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- precision: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- precision: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- precision: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- light: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- light: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- light: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- light: 5mA reserved module current is a policy assumption, not a characterized device maximum.
- light: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- imu: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- imu: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- imu: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- imu: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- imu: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- accel: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- accel: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- accel: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- accel: 5mA reserved module current is a policy assumption, not a characterized device maximum.
- accel: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- ambient: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- ambient: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- ambient: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- ambient: 5mA reserved module current is a policy assumption, not a characterized device maximum.
- ambient: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- humidity2: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- humidity2: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- humidity2: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- humidity2: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- humidity2: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- humidity2: SHT40 heater is disabled in generated firmware; heater operation requires a separate power review.

Calculated load: `{"ok": true, "errors": [], "rail_loads_ma": {"3.3": 76.552}, "gpio_load_ma": 0.0}`

## Build and inspect
```sh
pio run -e target
```

Open wiring.svg in a browser or image viewer; netlist.json lists every physical wire.
Compile and electrical checks run locally. Optional ngspice simulation models voltages and currents.
Run gpio-plan simulate PROJECT_ID with the [simulation] extra and local ngspice console installed.
Electrical scenarios do not execute firmware or emulate sensor/display protocols.
Use the project CLI for a tracked compile and approval-gated flash.

## Arduino IDE
Open sketch/sketch.ino. Install the matching board core and libraries from
platformio.ini (remove registry owner prefixes when searching Arduino Library Manager).
Board FQBN hint: `esp32:esp32:esp32s3:FlashSize=8M,PSRAM=opi,USBMode=hwcdc,CDCOnBoot=default`.
ESP32 firmware targets Arduino-ESP32 2.0.17 (the pinned PlatformIO platform); core 3.x PWM APIs differ.
The sketch path is an alternate entry point; PlatformIO builds only src/main.cpp.
