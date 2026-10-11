# Wiring review: Espressif ESP32-S3-DevKitC-1 v1.1 / ESP32-S3-WROOM-1-N8

Generated firmware is a component exercise scaffold:
LEDs blink/dim, inputs print, DS18B20 temperatures print, and OLEDs show a ready message.
Power the board through USB. Disconnect power while assembling. Common ground is required.

| Signal | Physical board pin |
| --- | --- |
| status.A | 35 |
| start.SIG | 21 |
| dial.SIG | 1 |
| temperature.DQ | 36 |

## Parts and assembly
- status: red LED, 680 ohm series resistor; cathode to ground.
- start: normally open button between assigned pin and ground; internal pull-up.
- dial: 10k potentiometer endpoints to 3.3V and ground; wiper to SIG.
- temperature: DS18B20 VDD to 3.3V, ground, DQ signal; 4.7k pull-up DQ to VDD.

## Checks and assumptions
- Board powered by USB; all components share ground.
- Power budgets are conservative MVP policies, not a complete electrical sign-off.
- Review exact module, PCB revision, component profile assumptions and actual wiring.
- Exact v1.1 N8 module with no PSRAM; GPIO35-37 do not use an octal PSRAM bus.
- GPIO38 onboard RGB LED stays excluded; USB/JTAG reservations apply.
- status: Red indicator LED; pessimistic current bound uses Vf=0 and 5% resistor/supply tolerance.
- status: Every LED gets its own external resistor; not for strips or power LEDs.
- start: Internal pull-up; pressed reads LOW; polling, no debounce or ISR.
- dial: 10k, 5% tolerance, endpoints powered at board logic voltage.
- dial: No external analog voltage; rail-to-rail wiper output.
- temperature: External 4.7k pull-up to same logic rail; no parasite power.
- temperature: One probe per pin in this MVP; firmware reads index 0.

Calculated load: `{"ok": true, "errors": [], "rail_loads_ma": {"3.3": 8.305}, "gpio_load_ma": 5.364}`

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
Board FQBN hint: `esp32:esp32:esp32s3:FlashSize=8M,PSRAM=disabled,CDCOnBoot=default`.
ESP32 firmware targets Arduino-ESP32 2.0.17 (the pinned PlatformIO platform); core 3.x PWM APIs differ.
The sketch path is an alternate entry point; PlatformIO builds only src/main.cpp.
