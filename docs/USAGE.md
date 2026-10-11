# GPIO Planner MCP

An MIT-licensed, local MCP server that turns a structured Arduino/ESP32 component list into an explainable pin plan, matching wiring and firmware, and a reviewable build. Python 3.11+; no API key or model subscription required for local tools or online registry search. General web research uses the AI assistant's own web-search/browser tools, when available; no separate search API key is needed.

**Version 0.5 scope:** 64 sensor/component entries and 27 boards, plus online Arduino/PlatformIO/GitHub library search, AVR/ESP32 manifests and documentation research. Six exact boards and 14 components support generation. Other entries and online discoveries are clearly marked references/candidates. See the [library guide](LIBRARY.md), [local catalog](../library/index.html), [online setup](ONLINE.md) and [AI research instructions](HOST_INSTRUCTIONS.md).

Wiring diagrams open directly in any SVG-capable browser or viewer. `netlist.json` is a plain local JSON artifact. Optional local ngspice simulation produces electrical voltage/current plots for LEDs, buttons and potentiometers. It does not execute firmware or emulate digital peripheral protocols. See [simulation setup and models](SIMULATION.md).

## Quick start

From this project folder in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,build]"
.venv\Scripts\gpio-plan.exe boards
.venv\Scripts\gpio-plan.exe plan examples/uno.json
.venv\Scripts\gpio-plan.exe generate examples/uno.json
```

On Linux/macOS, activate `.venv` and use `gpio-plan` directly:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev,build]'
gpio-plan generate examples/esp32s3.json
```

Generation returns a `project_id` and a folder under `generated/`. Use that actual ID in subsequent commands:

```sh
gpio-plan compile PROJECT_ID
gpio-plan prepare-flash PROJECT_ID COM5
gpio-plan approve-flash PROJECT_ID COM5
```

In PowerShell without activation, replace `gpio-plan` with `.venv\Scripts\gpio-plan.exe`. Replace `COM5` with the actual port (`/dev/ttyUSB0` or `/dev/cu.usbserial-...` on other systems).

First compilation downloads the pinned PlatformIO platform, compiler, Arduino core and libraries. `[build]` is optional for planning/generation. Network/toolchain errors return a failed or unavailable result; they are never reported as a successful build. All planning, electrical checks, diagram generation, compilation and approval run locally. Optional electrical simulation also runs locally with a separately installed ngspice console executable. No simulator account, token or hosted service is required.

On Windows, use a short checkout/cache path if the Xtensa compiler reports `CreateProcess: No such file or directory` even though it is installed. Deep toolchain paths can exceed legacy Windows limits. Set `PLATFORMIO_CORE_DIR` to a short writable cache directory before compiling; a temporary `subst` drive alias is another option. This project reports such failures instead of treating them as a validated build.

## Connect an MCP host

The server uses stdio and the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), pinned to the 1.x API family. Do not launch it with terminal output redirected into protocol stdout. Configure your MCP host with an absolute Python executable and a writable absolute project root:

```json
{
  "mcpServers": {
    "gpio-planner": {
      "command": "C:/path/to/gpio-mcp/.venv/Scripts/python.exe",
      "args": ["-m", "gpio_mcp.server"],
      "env": {
        "GPIO_MCP_PROJECT_ROOT": "C:/path/to/gpio-mcp/generated"
      }
    }
  }
}
```

This is the common `mcpServers` configuration shape; your host may name the top-level key differently. The Python package must be installed in that executable's environment. On Linux/macOS use `/absolute/path/.venv/bin/python`. No host configuration is modified automatically by this project.

The library adds Nano, Mega 2560, classic ESP32 DevKitC V4 WROOM-32E-N4, and S3 v1.1 N8 profiles alongside the original Uno and S3 N8R8. Use `gpio-plan library --type board --supported-only` for exact IDs.

Suggested first prompt: “Use GPIO Planner to plan an Uno R3 with a PWM status LED, button, 10k potentiometer and powered DS18B20. Show pin choices and electrical assumptions, then generate and compile the project.”

| Tool | Purpose |
| --- | --- |
| `list_boards` | Ready board profiles; optionally include reference entries |
| `search_library` | Search/filter/paginate boards and components with support status |
| `get_component_profile` | Full electrical profile, driver contract and sources |
| `online_sources` | Online providers, configuration and research instructions |
| `search_online_libraries` | Arduino/PlatformIO/GitHub firmware candidates; no install |
| `search_online_boards` | AVR/ESP32 PlatformIO manifest IDs |
| `get_online_board` | Build manifest and missing electrical evidence |
| `search_online_docs` | Prepare queries for the AI host's own web-search/browser tools |
| `fetch_online_document` | Primary-source text or PDF identification |
| `get_board_profile` | Capabilities, reservations, rails, aliases and sources |
| `lookup_components` | Paged component lookup including integration status |
| `plan_design` | Explainable deterministic constraint allocation |
| `validate_design` | Independently check a supplied assignment |
| `generate_project` | Write a complete reviewed project |
| `compile_project` | Build with PlatformIO and track artifact hashes |
| `simulate_project` | Local electrical scenarios, voltage/current plots and CSV (ngspice) |
| `prepare_flash` | Return board/port/build review and request local approval |

The `research_hardware` MCP prompt guides source research and citations before design. The server also supplies initialization instructions. Online reads report sources, retrieval times and cache status; they never overwrite trusted profiles. Set `GPIO_MCP_OFFLINE=1` to disable online discovery. No Wokwi account or service is involved.

## Sensor and board libraries

```sh
gpio-plan library --type component --category environment --supported-only
gpio-plan library --type component --category motion --interface I2C
gpio-plan library --type board --supported-only
gpio-plan component bme280-3v3-i2c
gpio-plan generate examples/sensor-library.json
gpio-plan online-libraries BME280 --source arduino
gpio-plan online-libraries BME280 --source platformio
gpio-plan online-boards esp32-s3 --platform espressif32
gpio-plan online-docs BME280 --topic sensor
```

Nine new I2C sensor profiles generate actual readings: BME280, BMP280, AHT20, SHT31, BH1750, MPU6050, LIS3DH, VEML7700 and SHT40. Defaults and supported addresses are profile-specific, and conflicts across different models are rejected. The nine-sensor example uses alternate BMP280/SHT31 addresses to share one bus.

The new sensor profiles qualify 3.3V modules under explicit electrical and pull-up assumptions; direct 5V AVR connections are rejected. Reference entries cover many other sensors and boards, link to primary documentation, and expose missing integration steps. Unknown electrical values remain null. They do not enter the generator until a reviewed profile and driver are added. The library works offline and its data is included in the installed Python package. [Full library and extension guide](LIBRARY.md).

## Input contract

```json
{
  "board": "uno-r3",
  "reserved_pins": ["D13"],
  "components": [
    {"id": "status", "kind": "led", "pwm": true, "resistor_ohms": 680},
    {"id": "start", "kind": "button", "pins": {"SIG": "2"}},
    {"id": "dial", "kind": "potentiometer"},
    {"id": "temperature", "kind": "ds18b20"}
  ]
}
```

`pins` sets hard requirements, not preferences. Component IDs must be unique lowercase identifiers. Unknown fields, boards, components, pins and signal names are rejected. `supply_v`, if supplied, must match the board logic domain; no automatic voltage translator is assumed. `request.schema.json` contains the machine-readable schema, including all integrated board and component IDs. I2C `address` is optional; it defaults to the selected component profile, and overrides must match that profile's allowed addresses.

| Profile | Signal roles | Electrical contract |
| --- | --- | --- |
| `led` | `A` | Red indicator LED plus generated external series resistor; default 680 ohms; conservative 10mA bound |
| `button` | `SIG` | Normally open switch to ground, internal pull-up, LOW when pressed |
| `potentiometer` | `SIG` | 10k linear pot, same logic supply, ADC wiper |
| `ds18b20` | `DQ` | Powered 3-wire sensor, external 4.7k pull-up to same supply, one probe per GPIO |
| `ssd1306-3v3-i2c` | `SDA`, `SCL` | Qualified 3.3V-only 128x64 module, address 60 or 61, no onboard pull-ups, assumed maximum 30mA |

The OLED profile is an explicit module contract, not a claim that every SSD1306 breakout has these electrical properties. Verify it against your part. Uno direct OLED wiring is rejected under this profile; supporting a 5V-tolerant breakout or voltage translator needs a separate profile. I2C shares one bus only, requires distinct addresses, and receives one pair of external 4.7k pull-ups. Additional buses and SPI/UART devices are future phases.

For the exact S3, boot strapping, PSRAM and onboard RGB LED pins stay excluded. Native USB and external JTAG stay reserved unless `preserve_usb` / `preserve_jtag` is explicitly false. Serial programming pins stay reserved. Analog allocation uses ADC1 only. See [board and component provenance](PROFILES.md).

## Generated files

Every project includes:

- `request.json` and `plan.json`: original normalized inputs, assignments, rejected candidates and assumptions.
- `netlist.json`: native physical connections, terminal definitions, series resistors and pull-ups. See [format documentation](NETLIST.md).
- `wiring.svg` and `WIRING.md`: human-readable connection diagram, parts and assembly review.
- `src/main.cpp` and `platformio.ini`: pinned Arduino-framework PlatformIO build.
- `sketch/sketch.ino`: equivalent Arduino IDE sketch; install matching core/libraries manually.

Firmware exercises components: LEDs blink/dim, buttons and ADC inputs print, DS18B20 and integrated I2C sensor readings print, OLEDs show a ready message. It is a scaffold, not arbitrary application logic generated from natural language. DS18B20 conversion is blocking; buttons use polling without debounce. ADC values are raw and uncalibrated.

The S3 build uses Arduino-ESP32 2.0.17 via `espressif32@6.12.0` and explicit `qio_opi`/PSRAM settings. Its LEDC code uses core 2.x APIs; moving to core 3.x requires changing those calls.

## Electrical simulation

Install `.[simulation]` and the local ngspice console executable as described in [simulation setup](SIMULATION.md). Use the same managed ID returned by generation:

```sh
gpio-plan simulate PROJECT_ID --scenario examples/electrical-scenario.json
```

Open the returned `report.html` for voltage/current plots and measurements. The supplied scenario presses the button, changes the potentiometer and applies LED PWM. Each run saves a SPICE circuit, sample CSV, plots, explicit model assumptions and input/source hashes. Simulation can run without compilation. All integrated sensor/OLED profiles model their power loads and idle pull-ups; MCU instructions, firmware, temperature readings and I2C/OneWire transactions are outside this electrical model.

Ready-to-view local results are in `examples/simulation/uno/report.html` and `examples/simulation/esp32s3/report.html`. To reproduce them, generate a project and run the example scenario. The ngspice executable is not bundled with the source.

## Approval before flashing

No MCP tool can upload or accept an `approved=true` value. `prepare_flash` requires a successful compile and returns a digest binding the board, explicit port, generated sources and build binaries. The local `approve-flash` command:

1. Requires an interactive terminal.
2. Prints the current review.
3. Requires a typed phrase containing the project ID, port and review digest.
4. Rechecks files and binaries immediately before uploading with PlatformIO's `nobuild` target.

Cancellation, stale builds or modified artifacts stop upload. The user must verify the actual board, wiring and power arrangement; software cannot inspect a physical circuit or authorize the correct device automatically. No hardware is flashed by tests or example generation. The gate protects this workflow, not a hostile local process with filesystem/terminal access. Compiler, framework and PlatformIO installation are trusted dependencies.

Managed generated projects must remain unchanged to use tracked compile/flash tools. Edit the input and generate a fresh project for changes. For custom firmware, copy the project outside the managed root and use ordinary development tools; it leaves this approval workflow. Each generation receives a new ID; normal file tools can remove obsolete generated projects.

## Development and phased delivery

```sh
python -m pytest -q
ruff check .
ruff format --check .
```

Tests cover aliases, exact board exclusions, voltage/current errors, shared buses, allocation against a small independent brute-force oracle, firmware/diagram agreement, artifact tampering, cancellation/stale approval, a real MCP stdio handshake/tool exchange, bounded simulation inputs, and failure handling. With ngspice installed, integration tests independently check LED current, PWM averages, button/divider voltages and idle peripheral loads. Uploads in tests are mocked. `scripts/check_firmware.py` separately runs real example builds and exits nonzero on failures.

The [local validation record](VALIDATION.md) documents successful builds for all six integrated boards and the nine-sensor firmware, native wiring checks and remaining hardware limits. `examples/rendered/` contains ready-to-inspect generated wiring and firmware for all seven examples; use the JSON requests to create managed projects for tracked builds and approvals.

Version 0.5.2 uses the host AI's web-search/browser tools for documentation research and retains the Windows stdio fixes verified against an actual MCP host/client. To reproduce the end-to-end client test, install `[simulation,build]` and ngspice as described above, then run:

```sh
python scripts/test_mcp_host.py --root generated/host-test --output generated/host-test-reports --online --compile
```

This exercises all 17 tools and the research prompt, compiles Uno and nine-sensor ESP32 firmware, and requests flash reviews without uploading. It saves diagrams, source, simulation plots and JSON evidence. `--online` uses real network providers; `--compile` downloads missing toolchain/library dependencies. The host test does not modify MCP host settings or register the server into an existing chat. Use the host's MCP configuration for that separate connection.

See [architecture and phased roadmap](ARCHITECTURE.md) and [contribution instructions](../CONTRIBUTING.md). Curated profiles, constraints, solver, artifacts, compiler, standalone wiring, local electrical simulation, human upload approval and online research are implemented. Automatic datasheet extraction/profile promotion, SPI/UART, level shifting, advanced applications and physical test fixtures remain future work.

## License

Project code: [MIT](../LICENSE). Linked datasheets and documentation retain their respective owners' licenses; they are referenced, not redistributed. Arduino cores, sensor libraries and PlatformIO have their own licenses. Optional ngspice and matplotlib have their own licenses and are installed separately. Planning, generation and compilation do not require a simulator.
