# Build your Desk Buddy

This reference design uses an **Espressif ESP32-S3-DevKitC-1 v1.1 with
ESP32-S3-WROOM-1-N8R8** (8 MB flash, 8 MB octal PSRAM). This board choice is provisional;
your board and exact breakout models have not been confirmed. A different revision
or memory variant needs a fresh MCP plan and matching build settings. The official
[Espressif v1.1 guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html)
documents the board variants, header labels, USB ports and memory restrictions.

![Circuit diagram](../../docs/images/deskbuddy-circuit.png)

## What it does

The OLED blinks and looks around. Short presses cycle neutral, happy and curious
faces. Hold the button for at least 850 ms to switch between face and temperature,
humidity and light readings. The first tap while dimmed wakes it; tap again to change
expression. Below 10 lux or after 90 seconds without interaction, it dims and shows
sleepy eyes. A button interaction keeps it bright for six seconds. It uses Celsius,
reads sensors once per second and reports diagnostics over USB serial at 115200 baud.

The first version uses a pushbutton. Capacitive touch would need an additional
reviewed component profile or a separate board-specific touch implementation.

## Parts to obtain and qualify

| Qty | Part | Required properties |
| --- | --- | --- |
| 1 | ESP32-S3-DevKitC-1 | Exact v1.1 / WROOM-1-N8R8 reference variant |
| 1 | OLED breakout | SSD1306, 128×64, I2C, 3.3 V supply/logic, address 0x3C, internal reset arrangement |
| 1 | Temperature/humidity breakout | BME280, 3.3 V I2C, address 0x76; verify it is BME280 rather than BMP280 |
| 1 | Light breakout | BH1750FVI, 3.3 V I2C, address 0x23 |
| 1 | Button | Normally open momentary switch |
| 2* | 4.7 kΩ resistors | One shared I2C pull-up pair under the current profile contract |
| 1 | Breadboard | Enough room for the board and three modules; check board width |
| 1 set | Jumper wires | Short signal runs and suitable connectors for your headers |
| 1 | USB data cable | Matches the official board's USB-to-UART Micro-USB port |
| Optional | Enclosure / standoffs | Size after measuring your actual boards and connectors |

`parts.csv` is an editable qualification checklist, not a verified seller-specific
shopping list. Exact module part numbers remain unresolved. Verify supply and logic
voltage, pull-ups, geometry, reset requirements and address straps from their schematics.

*Current profiles explicitly assume **no onboard I2C pull-ups**. Many breakouts have
them. Inspect the actual schematic before adding these two resistors. If onboard
pull-ups exist, review their voltage and combined resistance, create/test a matching
profile and revise the netlist; the current generated circuit is not a verified
match for that module. Never connect a bus pulled up to 5 V to this design.

## Every connection

Use the board's printed GPIO labels, not a guessed physical header position.
Module header order varies: follow its printed labels and schematic.

| Board connection | Connect to |
| --- | --- |
| 3V3 | VCC of OLED, BME280 and BH1750 |
| GND | GND of all three modules and one button terminal |
| GPIO 8 | SDA of all three modules |
| GPIO 9 | SCL of all three modules |
| GPIO 21 | Other button terminal; firmware enables INPUT_PULLUP |
| 3V3 → 4.7 kΩ → GPIO 8 | SDA pull-up, only under the reviewed no-onboard-pull-up contract |
| 3V3 → 4.7 kΩ → GPIO 9 | SCL pull-up, same condition |

The MCP's [netlist](netlist.json) and [wire-by-wire SVG](wiring.svg)
are the authoritative generated connections. The schematic is a readable view of
the same mapping; junction dots indicate connections. It is not a physical layout.

Address straps are part of module qualification, not automatically modeled wires:

- OLED: select **0x3C** using the module's documented SA0/address jumper. Some 128×64
  modules use 0x3D. A module requiring a separate reset signal needs a revised profile.
- BME280: SDO low selects **0x76**; CSB high selects I2C. Only wire these if your module
  exposes them and its schematic requires it; it may already have straps.
- BH1750: ADDR low selects **0x23**; confirm your module's strap, rather than leaving
  an unqualified input floating.

The [Bosch BME280 datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)
documents I2C/SDO/CSB configuration. The
[ROHM BH1750FVI technical note, Rev. D](https://www.mouser.de/datasheet/2/348/Rohm_11162017_ROHMS34826-1-1279292.pdf)
is manufacturer-authored and hosted by Mouser; it gives chip operating voltage
2.4–3.6 V and address selection. The
[upstream BH1750 library](https://github.com/claws/BH1750) documents the 0x23/0x5C
addresses and driver interface. The [SSD1306 datasheet](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf)
describes the controller; none of these chip documents establishes an unknown
breakout's regulator, resistors or reset circuit.

## Why these pins and how power works

GPIO 8 and 9 are exposed, compatible bus pins under this exact profile. All three
I2C devices can share them because their addresses differ. GPIO 21 is a separate
digital input. The plan preserves native USB GPIO 19/20 and external JTAG 39–42;
it excludes PSRAM pins 35–37, boot strapping pins, the onboard RGB pin 38 and
USB-to-UART pins 43/44. The MCP explanations are retained in `plan.json`.

Power the board from its USB-to-UART port and power the modules from the board's
regulated 3V3 output. Only USB supplies the board in this reference setup.
The solver reserves **46.852 mA on the external 3.3 V rail** against its conservative
100 mA peripheral policy. OLED 30 mA, climate 10 mA and light 5 mA are module contract
reservations, not measured consumption or bare-chip maximum specifications. The
simulation models those loads as constant currents. MCU consumption, regulator losses,
USB input demand and actual module transients are outside that estimate. Confirm
the real module loads and board regulator performance before final assembly.

## Assemble and bring up

1. Verify the board revision, N8R8 marking and module schematics. Resolve pull-ups,
   reset arrangement and address straps before connecting anything.
2. Disconnect USB. Seat the board, connect common ground and 3.3 V rails, then wire
   SDA/SCL. Apply the reviewed pull-up arrangement. Keep wires short.
3. Wire the button between GPIO 21 and ground. On a four-leg tactile switch, two
   legs may already be connected internally: use terminals that connect only on a press.
4. Check continuity against the netlist while unpowered. Check for a short between
   supply and ground and verify every module's VCC/GND labels.
5. Connect USB power and check the 3.3 V rail at the modules. If it is wrong or a
   part heats unexpectedly, disconnect and correct the wiring.
6. Compile the firmware below. Flashing is a separate step requiring explicit user
   approval after confirming the real board, port, wiring and reviewed application.
7. After an approved upload, open serial at 115200. Expect I2C addresses 0x23, 0x3C
   and 0x76 and both sensor initializations OK. A responding address alone does not
   identify a chip; the BME280 driver also checks device identity during initialization.
8. Test button taps/holds, cover/uncover the light sensor, inspect sensor readings and
   wait 90 seconds to test dimming. These physical tests have not yet been performed.

If a sensor is absent, the face continues and its readings show `--`; initialization
occurs once at startup. Correct the wiring with power off and restart. A missing
OLED stops the application and reports the problem over serial. The program does
not automatically accept alternate addresses or reconnect missing sensors.

## Build and verify

Install PlatformIO, open `firmware` as the project directory and run:

```sh
pio run -e target
```

The included platform and library versions are pinned. The N8R8 configuration
selects 8 MB flash and octal PSRAM; do not replace it with the generic board defaults.
This build produces artifacts under `firmware/.pio/build/target` without uploading.
`firmware/sketch/sketch.ino` is the same application for Arduino IDE users, but only
the PlatformIO build was verified here. Arduino IDE requires Arduino-ESP32 2.0.17,
the matching S3 flash/PSRAM/UART settings and the exact library versions in the INI.

`diagnostic` contains the unmodified MCP-generated bring-up program. `firmware`
contains the separate face application. The MCP's integrity checks only manage the
original diagnostic project; editing the application does not change that managed
project. Neither folder has been uploaded to a board.

Reproduce design/artifact/simulation checks from this folder using a Python
environment with GPIO Planner installed from the sibling open-source project:

```sh
python -m pip install -e ../..
python -m unittest discover -s verification -p "test_*.py" -v
```

The supplied electrical simulation already ran locally with ngspice 41. Open
`simulation/report.html` for its waveforms, samples and model assumptions. It models
button voltage and nominal idle bus/power loads; it does not execute the face
firmware, model contact bounce, emulate I2C transfers, or validate physical sensors.
See `verification/TEST_REPORT.md` for measured results and remaining hardware checks.

## Enclosure layout

Put the OLED behind a front window, the button on the top/side and USB access at
the back. Put the climate sensor near a vent away from board/regulator heat and
the light sensor behind a separate opening shielded from OLED light. Keep the
board antenna edge clear of metal and nearby wiring. Use insulating standoffs and
strain relief; measure module holes, display opening and cable clearance before CAD.
No mechanically verified enclosure dimensions or printable model are supplied yet.
