# Sensor and board library: version 1.0.0

Version 0.5 adds [online discovery](ONLINE.md) and [AI research instructions](HOST_INSTRUCTIONS.md). Online candidates supplement research without changing the reviewed catalog below.

The offline library contains **64 sensor/component entries and 27 board entries**. **14 components and 6 exact board profiles support planning, wiring generation, firmware and electrical scenarios.** The other 50 components and 21 boards are documentation references, with explicit missing integration steps. Their electrical values remain unknown until reviewed; they cannot enter a generated design.

Open [`library/index.html`](../library/index.html) in a browser for a local searchable catalog. It filters hardware type, category and integration status and shows complete profiles and source links. Exported [`boards.json`](../library/boards.json), [`components.json`](../library/components.json) and [`manifest.json`](../library/manifest.json) are readable snapshots. No network request is made while searching; following a documentation link is optional.

## Search with CLI or MCP

```sh
gpio-plan library "bme280"
gpio-plan library --type component --category motion --interface I2C
gpio-plan library --type board --supported-only
gpio-plan library --type component --limit 20 --offset 20
gpio-plan boards --all
gpio-plan component bme280-3v3-i2c
gpio-plan profile mega2560-r3
```

MCP `search_library` accepts `query`, `entry_type` (`all`, `board`, `component`), `category`, `interface`, `supported_only`, `limit` (1..100) and `offset`. It returns support flags, source links, total count and next offset. `get_component_profile` returns a full entry; `get_board_profile` also accepts reference IDs. `lookup_components` returns full component profiles with paging. `list_boards` lists ready profiles by default; set `supported_only: false` to include references.

The design schema lists only integrated IDs. Looking up a reference does not qualify it for allocation. No approximate board matching is used: a Nano ESP32, classic ESP32, S3 N8 and S3 N8R8 retain different identities.

## Boards ready for generation

| ID | Logic | Important routing/build details |
| --- | --- | --- |
| `uno-r3` | 5V | ATmega328P, A0-A5 / D14-D19 aliases, six PWM pins, I2C A4/A5 |
| `nano-atmega328p-new-bootloader` | 5V | Classic Nano 16MHz, new bootloader; A6/A7 are ADC-only and have no digital aliases |
| `mega2560-r3` | 5V | ATmega2560, 70 exposed GPIOs, 15 PWM pins, I2C 20/21, A0-A15 / D54-D69 aliases |
| `esp32-devkitc-v4-wroom32e-n4` | 3.3V | Exact classic ESP32 WROOM-32E-N4 4MB; input-only 34-39 have no pull-ups; flash/strap/UART exclusions; ADC1 only; I2C 21/22 |
| `esp32-s3-devkitc-1-v1.1-n8r8` | 3.3V | Existing S3 v1.1 N8R8 profile, octal PSRAM exclusions 35-37, explicit memory options |
| `esp32-s3-devkitc-1-v1.1-n8` | 3.3V | Exact S3 v1.1 N8 without PSRAM; GPIO35-37 available; onboard RGB GPIO38 excluded |

The planner keeps board-specific aliases, capabilities, reservations, I2C defaults, ADC policy and PWM budgets. AVR boards no longer pass through ESP32 assumptions. Classic ESP32 input-only pins can be ADC inputs but cannot use the button profile, which needs an internal pull-up. Current budgets remain conservative project policies. USB board discovery and physical hardware verification are separate future work.

References include Uno R4 Minima/WiFi, Nano Every/33 IoT/33 BLE Rev2/RP2040 Connect/ESP32, old-bootloader Nano, Leonardo, Micro, MKR Zero, Due, Zero, other ESP32/C3/C6/S2 variants, Pico/Pico W/Pico 2/Pico 2 W. See the searchable catalog for exact reference IDs and sources.

## New sensor drivers

The original LED, button, potentiometer, DS18B20 and SSD1306 profiles remain available. Nine new sensor profiles generate matching Arduino firmware with actual read calls:

| Profile | Readouts | Addresses (hex) | Reserved module current | Pinned driver |
| --- | --- | --- | --- | --- |
| `bme280-3v3-i2c` | Temperature, humidity, pressure | 76, 77 | 10mA | Adafruit BME280 2.2.4 |
| `bmp280-3v3-i2c` | Temperature, pressure | 76, 77 | 10mA | Adafruit BMP280 2.6.8 |
| `aht20-3v3-i2c` | Temperature, humidity | 38 | 10mA | Adafruit AHTX0 2.0.5 |
| `sht31-3v3-i2c` | Temperature, humidity | 44, 45 | 10mA | Adafruit SHT31 2.2.2 |
| `bh1750-3v3-i2c` | Illuminance | 23, 5C | 5mA | BH1750 1.3.0 |
| `mpu6050-3v3-i2c` | Acceleration, gyro, temperature | 68, 69 | 10mA | Adafruit MPU6050 2.2.6 |
| `lis3dh-3v3-i2c` | Acceleration | 18, 19 | 5mA | Adafruit LIS3DH 1.3.0 |
| `veml7700-3v3-i2c` | Illuminance | 10 | 5mA | Adafruit VEML7700 2.1.6 |
| `sht40-3v3-i2c` | Temperature, humidity | 44 | 10mA | Adafruit SHT4x 1.0.5 |

Each is a **qualified 3.3V module contract**, not a universal claim about all bare chips or breakouts. The module must accept 3.3V power and logic, have the selected address and I2C mode straps configured, and have no onboard pull-ups under this profile. The generator adds one shared 4.7k pull-up pair. GPIO voltage must match the supply domain, so direct connection of these profiles to a 5V Uno/Nano/Mega is rejected. A reviewed level-shifting or 5V-qualified module profile is needed for that use.

The reserved currents in this table are **policy assumptions to verify against the actual module**, not manufacturer absolute maxima. SHT40 firmware disables its heater. IRQ pins are unused; drivers poll. No third-party driver source is vendored: PlatformIO installs pinned libraries, with separately licensed transitive dependencies.

## Multiple sensors on one bus

`examples/sensor-library.json` includes all nine new sensors on one S3 N8R8 I2C bus. It sets BMP280 to 0x77 because BME280 uses 0x76, and SHT31 to 0x45 because SHT40 uses 0x44. Set the actual address straps accordingly. The generated program reports each sensor's readouts over serial every 500ms. Init failure stops the exercise and identifies the part; drivers that report a failed event read print a failure message instead of reading uninitialized data.

```sh
gpio-plan generate examples/sensor-library.json
gpio-plan compile PROJECT_ID
gpio-plan simulate PROJECT_ID
```

Mixed sensor/display consumers share the same allocated SDA/SCL pair and a single pull-up pair. Address conflicts are checked **across different sensor models**, not just duplicate devices. Defaults and overrides must belong to each profile's supported address set. No dynamic address reprogramming, I2C multiplexer, multiple buses or bus-capacitance calculation is included.

## Electrical simulation

New sensors use nominal constant supply-current loads from their profile budget plus the actual shared wiring and pull-ups. The simulator does **not** synthesize environmental readings or execute sensor protocols/firmware. It checks electrical scenarios only. All six board profiles use their own ADC bit count, nominal pull-up and PWM defaults in this model. See [simulation scope](SIMULATION.md).

## Extending the library

Reference metadata lives in packaged `data/reference_boards.json` and `data/reference_components.json`. Working I2C contracts live in `data/i2c_sensors.json`; fixed code templates live in `drivers.py`. Board pin/build profiles remain declarative Python factories. The library version is independent of the package version.

To promote a reference, review exact module identity, supply/logic, terminals, address selection, current policy, pull-ups and driver behavior. Add the integrated schema ID and profile, tests for aliases/voltage/address/resource conflicts, actual compilation and electrical checks. Adding a documentation entry alone never enables generation. Unknown fields remain null, rather than receiving guessed values.

Rebuild the exported catalog after changes:

```sh
python scripts/export_library.py
python -m pytest -q
python scripts/check_firmware.py
```

Tests cover support boundaries, filtered/paged search, schema/registry agreement, Nano analog-only pins, Mega aliases/PWM, S3 memory variants, classic ESP32 pull-up restrictions, each new sensor's wiring/driver/dependencies, cross-model addresses and real idle-load simulation. Source links are manufacturer documentation or official driver maintainers. Reference links do not imply the entire hardware profile has been electrically validated.
