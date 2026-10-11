# Wiring review: Espressif ESP32-S3-DevKitC-1 v1.1 / ESP32-S3-WROOM-1-N8R8

Generated firmware is a component exercise scaffold:
LEDs blink/dim, inputs print, DS18B20 temperatures print, and OLEDs show a ready message.
Power the board through USB. Disconnect power while assembling. Common ground is required.

| Signal | Physical board pin |
| --- | --- |
| face.SDA | 8 |
| face.SCL | 9 |
| climate.SDA | 8 |
| climate.SCL | 9 |
| light.SDA | 8 |
| light.SCL | 9 |
| pet.SIG | 21 |

## Parts and assembly
- face: qualified 3.3V 128x64 SSD1306 module; address 0x3c.
- climate: Bosch BME280 qualified 3.3V I2C module; address 0x76. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- light: ROHM BH1750FVI qualified 3.3V I2C module; address 0x23. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- pet: normally open button between assigned pin and ground; internal pull-up.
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
- face: Profile contract, not universal breakout specs: VCC and pull-ups 3.3V.
- face: User must verify 30mA maximum and 128x64 geometry for actual module.
- face: No onboard pull-ups; generator adds one pair of 4.7k bus pull-ups.
- face: Reject Uno direct connection; level-shifting adapter is future work.
- climate: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- climate: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- climate: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- climate: 10mA reserved module current is a policy assumption, not a characterized device maximum.
- climate: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- light: Qualified 3.3V module profile, not a universal bare-chip or breakout specification.
- light: VCC and logic at 3.3V; I2C mode and address straps configured; unused IRQ pins are not connected.
- light: No onboard I2C pull-ups: generator adds one shared 4.7k pair. Verify actual module before wiring.
- light: 5mA reserved module current is a policy assumption, not a characterized device maximum.
- light: Sensor readings use a pinned Arduino driver; simulation covers nominal idle power and pull-ups only.
- pet: Internal pull-up; pressed reads LOW; polling, no debounce or ISR.

Calculated load: `{"ok": true, "errors": [], "rail_loads_ma": {"3.3": 46.852}, "gpio_load_ma": 0.0}`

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
