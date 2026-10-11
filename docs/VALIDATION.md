# Validation record: version 0.5.2

Verified locally on Windows/Python 3.12 on 2026-10-11: **146 tests passed with no skips**, including real stdio host-search handoff, offline handling, invalid-query rejection and legacy-key isolation. Code/format checks and 25 fresh end-to-end MCP checks passed, including live registry discovery, primary-document retrieval, Uno/nine-sensor generation and local electrical simulation. A fresh MCP process advertised host-search instructions and returned a structured search action without a key or provider request. The 0.5.2 wheel built successfully; seven existing board/example builds were rechecked against source and firmware hashes during packaging.

The AI host executed that query using this chat's own web-search tool and opened Espressif's [exact v1.1 board guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html). The server handoff itself does not claim to execute a search. The existing active-chat MCP process still held version 0.5.1 when checked; new initialization/tool descriptions load on connection refresh. The host can use its web tools immediately regardless.

Version 0.5.2 removes the built-in Brave provider and changes the documentation-search response to `host_search_required`, with `host_action`, empty `results`, `performed_search=false` and `requires_api_key=false`. Offline behavior, curated-profile boundaries and human flashing approval remain enforced. Firmware/generation/simulation code is unchanged; the successful direct-chat Uno and S3 builds below remain prior validation evidence rather than newly repeated builds.

## Prior version 0.5.1 record

Verified locally on Windows with Python 3.12 on 2026-10-11.

| Check | Result |
| --- | --- |
| Automated tests | 138 passed, including cold-start real MCP simulation and protocol-stdin isolation regressions; 13 numerical ngspice integration cases |
| Code checks and formatting | Passed |
| Installed platform host | Codex app-server 0.162.0-alpha.17.2 started the server and discovered all 17 tools with temporary process configuration |
| End-to-end MCP client | All 29 live checks passed; all 17 tools and research prompt exercised, online discovery, Uno/nine-sensor S3 generation, simulation, real compilation and approval reviews |
| Library | 64 sensor/component entries, 27 boards; schema/registry support flags match; filtered/paged lookup and reference boundaries passed |
| Standalone catalog | JavaScript execution and search/type/support filters passed; exported JSON includes all entries |
| Online discovery | Live Arduino/PlatformIO/GitHub library searches, ESP32 board-ID search, AVR/ESP32 manifest reads and Espressif document fetch passed |
| Online failure handling | Cache refresh/stale fallback, offline mode, rate limits, malformed data, bounded reads, redirect restrictions and secret omission tested |
| General web search | Missing-key browser-link fallback tested; Brave requests verified with mocked API only, as no live key was configured |
| Firmware | All six integrated board examples and the nine-sensor example compiled with pinned PlatformIO platforms/libraries |
| Native wiring | Physical endpoints validated; bus consumers share one SDA/SCL and pull-up pair; firmware uses the same plan |
| Electrical simulation | Local ngspice 41; each integrated board and all nine new sensor loads verified; models remain nominal scenarios |
| Physical hardware upload | Not run; approval/cancellation/stale-build paths tested with mocked upload |

## Firmware builds

Firmware templates and integrated profiles are unchanged from version 0.4. The builds below were rechecked against current generated source and binary hashes; online discovery does not change dependencies or artifacts.

Version 0.5.1 fixes two issues found in live Windows stdio testing: plotting dependencies are loaded before the MCP stdin reader starts, and compiler/simulator children receive closed stdin instead of the protocol pipe. New regressions verify a cold-start simulation returns and subprocesses cannot consume host protocol input. Fresh Uno and nine-sensor S3 builds passed through actual MCP tool calls. No upload was performed.

Native platform validation covers installed Codex host startup/discovery and SDK client tool calls. The current desktop's control socket was unavailable, so the server was not registered into this already-running chat. Global host settings were not changed. The separate platform report contains these scope limits and configuration instructions.

| Example | Flash bytes | RAM bytes | Result |
| --- | ---: | ---: | --- |
| Uno R3 | 6,276 | 289 | Passed |
| Classic Nano, new bootloader | 6,276 | 289 | Passed |
| Mega 2560 Rev3 | 7,324 | 289 | Passed |
| ESP32-S3 v1.1 N8R8 | 327,777 | 19,996 | Passed |
| ESP32-S3 v1.1 N8 | 294,313 | 19,360 | Passed |
| Classic ESP32 DevKitC V4 WROOM-32E-N4 | 310,937 | 22,280 | Passed |
| Nine-sensor S3 N8R8 | 325,629 | 19,868 | Passed |

The nine-sensor build contains BME280, BMP280, AHT20, SHT31, BH1750, MPU6050, LIS3DH, VEML7700 and SHT40 drivers together, with unique addresses on one bus. Alternate straps must be set on physical modules. Actual readings and physical hardware behavior were not tested.

The long Windows Xtensa toolchain path required a temporary short drive alias. The OneWire dependency emits two ESP32 preprocessor warnings; builds passed. Source and binary hashes are recorded in local managed projects.

Ready-to-inspect wiring/firmware is in `examples/rendered/`. Electrical plots and numerical results are in `examples/simulation/`. These are portable review copies; generate new managed IDs from the JSON requests for tracked builds/approval. Binaries, compiler caches and ngspice are absent from the source archive.

The backend was conda-forge Windows ngspice-exe 41 with matplotlib 3.11.2. Models and reserved module currents are engineering assumptions; they do not characterize real breakouts. Firmware and I2C/OneWire protocols are outside electrical simulation. See [library contracts](LIBRARY.md) and [simulation assumptions](SIMULATION.md).

CI includes Windows/Linux tests, all seven firmware examples and real ngspice integration. Hosted CI has not been run because the project has not been published to a repository.
