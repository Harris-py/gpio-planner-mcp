# Wiring review: Espressif ESP32-DevKitC V4 / ESP32-WROOM-32E-N4

Generated firmware is a component exercise scaffold:
LEDs blink/dim, inputs print, DS18B20 temperatures print, and OLEDs show a ready message.
Power the board through USB. Disconnect power while assembling. Common ground is required.

| Signal | Physical board pin |
| --- | --- |
| status.A | 17 |
| start.SIG | 16 |
| dial.SIG | 36 |
| climate.SDA | 21 |
| climate.SCL | 22 |
| light.SDA | 21 |
| light.SCL | 22 |

## Parts and assembly
- status: red LED, 680 ohm series resistor; cathode to ground.
- start: normally open button between assigned pin and ground; internal pull-up.
- dial: 10k potentiometer endpoints to 3.3V and ground; wiper to SIG.
- climate: Bosch BME280 qualified 3.3V I2C module; address 0x76. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- light: ROHM BH1750FVI qualified 3.3V I2C module; address 0x23. VCC to 3.3V, common ground, SDA/SCL to the shared bus.
- I2C: one 4.7k pull-up from SDA to 3.3V and one from SCL to 3.3V for the shared bus.
  This profile assumes no onboard pull-ups. Do not add parallel resistors without reviewing the bus.

## Checks and assumptions
- Board powered by USB; all components share ground.
- Power budgets are conservative MVP policies, not a complete electrical sign-off.
- Review exact module, PCB revision, component profile assumptions and actual wiring.
- Exact WROOM-32E-N4 4MB variant; WROVER memory reservations differ.
- GPIO34-39 are input-only and have no internal pull-ups; 37/38 are not exposed.
- ADC1-only allocation; flash, boot strapping and programming pins stay excluded.
- Default I2C 21/22; external JTAG 12-15 is reserved by default.
- status: Red indicator LED; pessimistic current bound uses Vf=0 and 5% resistor/supply tolerance.
- status: Every LED gets its own external resistor; not for strips or power LEDs.
- start: Internal pull-up; pressed reads LOW; polling, no debounce or ISR.
- dial: 10k, 5% tolerance, endpoints powered at board logic voltage.
- dial: No external analog voltage; rail-to-rail wiper output.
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

Calculated load: `{"ok": true, "errors": [], "rail_loads_ma": {"3.3": 22.581}, "gpio_load_ma": 5.364}`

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
Board FQBN hint: `esp32:esp32:esp32:FlashSize=4M,PSRAM=disabled`.
ESP32 firmware targets Arduino-ESP32 2.0.17 (the pinned PlatformIO platform); core 3.x PWM APIs differ.
The sketch path is an alternate entry point; PlatformIO builds only src/main.cpp.
