# GPIO Planner MCP

**Turn Arduino and ESP32 project ideas into explainable GPIO plans, wiring diagrams and matching firmware.**

A local [Model Context Protocol](https://modelcontextprotocol.io/) server that gives
your AI assistant practical electronics tools: exact board profiles, a searchable
sensor catalog, a constraint solver, standalone SVG wiring, pinned Arduino/PlatformIO
builds and optional electrical simulation.

**Python 3.11+ · MIT · stdio MCP · local builds · no Wokwi dependency**

[Quick start](#quick-start) · [How it works](#how-it-works) ·
[Pictures and AI research](#pictures-and-ai-research) ·
[Supported hardware](#supported-hardware) · [Full usage guide](docs/USAGE.md)

![Desk Buddy reference circuit: OLED, climate sensor, light sensor and button on an ESP32-S3](docs/images/deskbuddy-circuit.png)

*A real project planned through this MCP: a USB-powered desk buddy with an OLED face,
a button, temperature/humidity sensing and ambient-light sensing. Its ESP32-S3 v1.1
N8R8 board is a provisional reference choice; actual modules and their pull-ups still
need qualification. [Explore the example](examples/deskbuddy/BUILD_GUIDE.md).*

## What it helps you do

- **Choose compatible GPIOs** while accounting for exposed pins, aliases, boot straps,
  flash/PSRAM, onboard functions, USB, JTAG, analog capability and peripheral requirements.
- **Understand every choice** through compatible candidates, excluded pins, assignment
  reasons and explicit electrical assumptions.
- **Find boards and sensors** in a bundled offline catalog; discover firmware libraries,
  board manifests and manufacturer documentation through online research.
- **See the connections** in a standalone SVG diagram, terminal-level JSON netlist and
  assembly review, including series resistors and pull-ups.
- **Generate matching code** as an Arduino sketch and PlatformIO project with pinned
  dependencies; compile locally and retain source/binary hashes.
- **Reject incompatible designs** such as pin ownership conflicts, duplicate I2C
  addresses, unsupported supply domains and modeled current-budget violations.
- **Inspect electrical scenarios** with local ngspice plots, CSV samples and explicit
  model assumptions.
- **Keep uploads under human control** with board/port/build review and a separate
  interactive local approval step before flashing.

Useful for learning electronics, breadboard prototypes, sensor stations, desk
companions and reproducible hardware examples for an AI coding assistant.

## How it works

```mermaid
flowchart LR
    A[Idea or confirmed part list] --> B[AI host prepares a structured request]
    B --> C[Exact board and component profiles]
    C --> D[Constraint solver and independent validation]
    D --> E[SVG wiring, netlist and firmware]
    E --> F[Local compilation]
    E --> G[Optional electrical simulation]
    F --> H[Review and interactive human approval]
    H --> I[Hardware upload]
```

1. **Describe the project.** The assistant collects the exact board revision,
   component models, supplies, addresses and any fixed or reserved pins.
2. **Check the evidence.** Curated profiles define capabilities and electrical
   contracts. Missing details require manufacturer documentation; unreviewed online
   discoveries stay separate from trusted profiles.
3. **Allocate and validate.** A deterministic solver uses minimum-remaining-values
   backtracking with forward checking. An independent checker validates the result.
4. **Generate artifacts.** The same plan drives the wiring, netlist and diagnostic
   firmware, keeping pins and addresses aligned.
5. **Build and inspect.** Compile with pinned PlatformIO dependencies, optionally
   simulate supported electrical scenarios, then review before uploading.

The server supplies hardware tools. Natural-language reasoning, vision and general
web search belong to the connected AI host.

## Pictures and AI research

A picture-capable assistant can read visible markings in photos of your board and
sensors, suggest candidate profiles and help compare planned connections with the
diagram. Confirm the exact model and revision against documentation before generation;
the MCP accepts structured requests, not image uploads.

Photos cannot establish invisible wiring, voltage tolerance, pull-up values or a
module's current requirements. Ambiguous markings remain unresolved. The server
does not reconstruct or electrically certify a physical circuit from a photo.

Try these prompts with your MCP host:

> Use GPIO Planner for a desk buddy with an SSD1306 OLED, BME280, BH1750 and button.
> Confirm the exact ESP32-S3 board, explain module assumptions, show the wiring,
> and generate and compile the diagnostic project.

> Here is a photo of my board and sensors. Read the visible model markings, check
> manufacturer documentation, and tell me which profiles match and what still needs
> checking before wiring.

> Explain why these GPIOs were selected, show the excluded pins, and validate my
> proposed changes before regenerating the wiring and firmware.

General web research uses the assistant's own search/browser tools when available;
no separate search API key is required. Online MCP tools also search Arduino,
PlatformIO and GitHub firmware sources and return provenance. Candidates are not
automatically installed or promoted into trusted electrical profiles.
[AI host instructions](docs/HOST_INSTRUCTIONS.md) · [Online discovery](docs/ONLINE.md).

## Quick start

Clone the repository and run these commands from its root. Planning and generation
need Python 3.11+; the optional `build` extra installs PlatformIO.

**Windows / PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,build]"
.venv\Scripts\gpio-plan.exe boards
.venv\Scripts\gpio-plan.exe generate examples/uno.json
```

**macOS / Linux**

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev,build]'
gpio-plan generate examples/uno.json
```

Generation returns a project ID and a folder under `generated/`. Use that actual ID:

```sh
gpio-plan compile PROJECT_ID
```

This builds without uploading. First builds download the pinned platform, toolchain,
Arduino core and libraries. In PowerShell without activation, use
`.venv\Scripts\gpio-plan.exe` instead of `gpio-plan`.

For the desk buddy reference design:

```sh
gpio-plan generate examples/deskbuddy/request.json
```

Generated firmware is a component exercise scaffold. The included
[`examples/deskbuddy/firmware`](examples/deskbuddy/firmware) adds an animated face,
debounced button and sensor screen as a separate application compiled with the MCP's
map. The generator does not invent arbitrary application behavior from natural language.

### Connect your AI assistant

Configure an MCP host that supports local stdio servers using absolute paths. A
common configuration shape is:

```json
{
  "mcpServers": {
    "gpio-planner": {
      "command": "C:/path/to/gpio-planner-mcp/.venv/Scripts/python.exe",
      "args": ["-m", "gpio_mcp.server"],
      "env": {
        "GPIO_MCP_PROJECT_ROOT": "C:/path/to/gpio-planner-mcp/generated"
      }
    }
  }
}
```

Use your real paths. On macOS/Linux the interpreter is `.venv/bin/python`. Host
configuration formats vary, and the package must be installed in that interpreter's
environment. This project does not modify host settings automatically.
[Detailed setup and commands](docs/USAGE.md).

## Supported hardware

Version **0.5.2** includes **27 board entries and 64 sensor/component entries**.
**Six exact boards and 14 component profiles support generation**; the remaining
entries are references with explicit missing integration steps.

| Integrated boards | Exact variant |
| --- | --- |
| Arduino Uno | R3 |
| Arduino Nano | ATmega328P, new bootloader |
| Arduino Mega | 2560 R3 |
| Espressif ESP32-S3-DevKitC-1 | v1.1 / WROOM-1-N8R8 |
| Espressif ESP32-S3-DevKitC-1 | v1.1 / WROOM-1-N8 |
| Espressif ESP32-DevKitC | V4 / WROOM-32E-N4 |

Integrated components: LED, button, potentiometer, DS18B20, SSD1306, BME280, BMP280,
AHT20, SHT31, BH1750, MPU6050, LIS3DH, VEML7700 and SHT40. Each has an explicit
electrical/module contract. The qualified 3.3 V I2C profiles reject a direct 5 V AVR
bus connection; level shifting requires a separately reviewed profile.

[Offline catalog](library/index.html) · [Library and extension guide](docs/LIBRARY.md) ·
[Profile provenance](docs/PROFILES.md).

## Wiring and simulation you can inspect

Projects include `request.json`, `plan.json`, `netlist.json`, `wiring.svg`, `WIRING.md`,
`src/main.cpp`, `sketch/sketch.ino` and `platformio.ini`. SVG diagrams are standalone;
netlists use the project's [native JSON format](docs/NETLIST.md).

![Voltage and current plots from local Uno electrical simulation](examples/simulation/uno/waveforms.png)

*Actual local ngspice output. These traces show modeled electrical behavior, not
execution of the firmware.*

Install `.[simulation]` and a local ngspice console executable for scenarios. Models
cover supported circuits and nominal sensor/display power loads. They do **not**
emulate MCU instructions, I2C/OneWire transactions, OLED content or temperature readings.
Actual modules, wiring, regulator performance and runtime behavior need physical
checks. [Simulation setup and limitations](docs/SIMULATION.md).

## MCP tools

| Area | Tools |
| --- | --- |
| Local profiles | `list_boards`, `get_board_profile`, `lookup_components`, `search_library`, `get_component_profile` |
| Online discovery | `online_sources`, `search_online_libraries`, `search_online_boards`, `get_online_board`, `search_online_docs`, `fetch_online_document` |
| Design | `plan_design`, `validate_design` |
| Artifacts and verification | `generate_project`, `compile_project`, `simulate_project` |
| Upload review | `prepare_flash` |

The `research_hardware` prompt guides evidence gathering. Set `GPIO_MCP_OFFLINE=1`
to disable online discovery. Local planning, validation and generation need no API
key; the AI host and downloaded dependencies have their own requirements.

## Flashing and validation

No MCP endpoint uploads firmware or accepts AI-provided approval. `prepare_flash`
binds the explicit board, port, sources and binaries to a review digest. The local
`approve-flash` CLI requires an interactive human to type the approval phrase and
rechecks artifacts before uploading. Custom applications outside the managed project
directory are outside this tracked workflow.
[Full approval behavior](docs/USAGE.md#approval-before-flashing).

Run checks locally; **this repository does not use GitHub Actions**:

```sh
python -m pytest -q
ruff check .
ruff format --check .
```

Tests cover allocation, aliases, exact-board exclusions, electrical conflicts,
artifact integrity, stdio MCP operation and approval handling. Optional ngspice tests
check electrical expectations. Test uploads are mocked; real example compilation
runs through `scripts/check_firmware.py`.
[Validation record](docs/VALIDATION.md) · [Contributing](CONTRIBUTING.md).

## Roadmap and license

Curated profiles, allocation, validation, generated wiring/diagnostic firmware,
local builds, electrical scenarios and online research are implemented. Additional
buses, SPI/UART, level shifting, automated datasheet extraction, further drivers and
physical test fixtures remain future work.
[Architecture and phased roadmap](docs/ARCHITECTURE.md).

Project source is [MIT licensed](LICENSE). Toolchains, Arduino cores, libraries,
ngspice, matplotlib and linked documentation retain their respective licenses.
