# Wiring review: Arduino classic Nano / ATmega328P / 5V 16MHz / new bootloader

Generated firmware is a component exercise scaffold:
LEDs blink/dim, inputs print, DS18B20 temperatures print, and OLEDs show a ready message.
Power the board through USB. Disconnect power while assembling. Common ground is required.

| Signal | Physical board pin |
| --- | --- |
| status.A | 3 |
| start.SIG | 2 |
| dial.SIG | A6 |
| temperature.DQ | 4 |

## Parts and assembly
- status: red LED, 680 ohm series resistor; cathode to ground.
- start: normally open button between assigned pin and ground; internal pull-up.
- dial: 10k potentiometer endpoints to 5.0V and ground; wiper to SIG.
- temperature: DS18B20 VDD to 5.0V, ground, DQ signal; 4.7k pull-up DQ to VDD.

## Checks and assumptions
- Board powered by USB; all components share ground.
- Power budgets are conservative MVP policies, not a complete electrical sign-off.
- Review exact module, PCB revision, component profile assumptions and actual wiring.
- A6/A7 are analog-only; they have no digital or PWM capabilities.
- Select the old-bootloader reference separately; this build targets the new bootloader.
- D0/D1 reserved for USB UART; D13 has the onboard LED.
- status: Red indicator LED; pessimistic current bound uses Vf=0 and 5% resistor/supply tolerance.
- status: Every LED gets its own external resistor; not for strips or power LEDs.
- start: Internal pull-up; pressed reads LOW; polling, no debounce or ISR.
- dial: 10k, 5% tolerance, endpoints powered at board logic voltage.
- dial: No external analog voltage; rail-to-rail wiper output.
- temperature: External 4.7k pull-up to same logic rail; no parasite power.
- temperature: One probe per pin in this MVP; firmware reads index 0.

Calculated load: `{"ok": true, "errors": [], "rail_loads_ma": {"5.0": 11.655}, "gpio_load_ma": 8.127}`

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
Board FQBN hint: `arduino:avr:nano:cpu=atmega328`.
ESP32 firmware targets Arduino-ESP32 2.0.17 (the pinned PlatformIO platform); core 3.x PWM APIs differ.
The sketch path is an alternate entry point; PlatformIO builds only src/main.cpp.
