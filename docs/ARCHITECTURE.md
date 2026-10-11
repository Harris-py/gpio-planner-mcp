# Architecture and phased roadmap

## Pipeline

```mermaid
flowchart LR
  Host[MCP host / CLI] --> Schema[Strict structured request]
  Schema --> Catalog[Exact board + curated components]
  Catalog --> Electric[Electrical constraints]
  Electric --> Solver[MRV finite-domain solver]
  Solver --> Check[Independent assignment validator]
  Check --> Render[One plan -> wiring + firmware]
  Render --> Build[PlatformIO compile + hashes]
  Render --> Spice[Native netlist to local ngspice]
  Spice --> Report[Electrical scenarios + plots + CSV]
  Build --> Review[Board + port + binary review]
  Review --> Human[Local interactive human approval]
  Human --> Upload[Upload without rebuild]
```

The language model collects the exact hardware and desired components, calls tools, and explains results. It does not decide electrical facts or bypass hard constraints. The server works without an LLM: the CLI exposes the same implementation. Unknown parts stay unknown until a reviewed profile exists.

## Modules and contracts

| Module | Responsibility |
| --- | --- |
| `models.py` | Pydantic request schema; bounded component counts, IDs and options |
| `catalog.py` | Six exact board profiles, integrated components, reservations, rail policies and sources |
| `library.py` | Versioned board/sensor discovery with support boundaries, filtering and pagination |
| `online.py` | Read-only registry/manifest/document discovery; bounded downloads, cache provenance and unreviewed candidates |
| `drivers.py` | Nine fixed I2C Arduino driver templates and pinned dependencies |
| `solver.py` | Electrical feasibility, bus/resource requirements, finite domains, allocation, independent validation |
| `generate.py` | Derive all emitted files from one plan; no AI-written executable hooks |
| `simulation.py` | Strict bounded electrical stimuli; native netlist translation; local ngspice; finite full-duration trace checks; plots |
| `projects.py` | Managed IDs, containment/integrity checks, compiler adapter, CLI-only upload gate |
| `server.py` | Official SDK stdio tools; no upload authority |
| `cli.py` | Offline planning, artifacts, build and explicit local approval |

Board profiles are declarative Python factories. Integrated I2C contracts and reference metadata are packaged JSON; fixed firmware templates remain code reviewed in Python. The searchable registry has 64 components and 27 boards, with explicit planning/firmware support flags. Reference entries cannot enter the generator. Readable JSON snapshots and a local searchable HTML catalog are exported from this registry. New profiles require code review, source links and tests. A future JSON registry can use versioned Pydantic profile models and signed/content-addressed releases without changing the planning contract.

## Constraint model

A variable is a component signal or a shared I2C bus signal. Each domain contains exposed, compatible canonical physical GPIOs after hard reservations. Board-specific aliases collapse before allocation. I2C SDA consumers share one variable, SCL consumers another; every other signal owns a distinct GPIO. Conflicting fixed requirements fail before search.

Electrical preprocessing checks modeled supply domains, LED current with tolerance, aggregate GPIO policy, rail budgets, I2C address uniqueness and PWM channel count. Per-pin filtering enforces fixed AVR peripheral mappings and ESP32 GPIO capabilities/reservations, including input-only pins without pull-ups. The model covers generated circuits, not arbitrary user netlists or unknown external voltages.

Search chooses the minimum remaining domain, removes occupied pins, and backtracks. Preferences preserve analog pads and Uno PWM pads and favor the standard S3 I2C pins. It returns the first feasible deterministic plan, not a globally optimal circuit. Every signal reports requirements, candidates, exclusions and whether the user fixed its pin. Unsatisfiable requests return domain evidence, not a claimed minimal unsatisfiable core. A node budget returns `search_limit` (unknown feasibility), never a false unsatisfiable claim.

The independent validator rebuilds electrical/domains constraints and checks a supplied map without invoking search. It rejects missing/extra roles, incompatible pins, physical alias conflicts and inconsistent bus wiring. Generated firmware and diagrams consume only validated plans.

## Build and approval boundary

Compilation runs a fixed argument list without shell interpolation. Managed projects reject changed generated artifacts and unexpected code/config files. Compilation records source and binary SHA-256 hashes. Failed build attempts invalidate previous success evidence. Native netlists list physical terminals and wires, and SVG diagrams are rendered from that same netlist. Endpoint and firmware consistency checks run locally. Optional local ngspice models circuit voltages and currents from the native netlist. Scenario and circuit hashes bind numerical results to stimuli, and full-duration finite traces are required for success. No firmware or digital protocol is executed.

Only a human-facing local CLI can upload, and only after explicit confirmation tied to the current build and port. The MCP interface has no upload/approval function. This approval boundary assumes a trusted local OS, package installation, toolchain and filesystem. It is not a sandbox against hostile local code, concurrent file mutation or a user deliberately running PlatformIO directly. Serial port identity and physical assembly still require user review.

## Phases

| Phase | Status / acceptance criteria |
| --- | --- |
| 1: focused MVP | Implemented: Uno R3 and exact S3 N8R8 v1.1; five component profiles; deterministic explainable allocation; electrical checks; wiring, firmware and examples; MCP and CLI; regression tests |
| 2: artifact validation | Compiler adapter implemented; real example build verification script and CI job. Native netlist endpoint checks, standalone SVG diagrams, and local ngspice electrical scenarios implemented; no hosted service |
| 3: hardware workflow | Approval-gated CLI implemented and mocked in tests. Hardware-in-loop verification, USB identity checks and recovery fixtures need actual boards |
| 4: catalog growth | Versioned library, 14 integrated components, six boards; online Arduino/PlatformIO/GitHub candidates, AVR/ESP32 manifests, primary document fetch/cache and optional web search. Research prompt/instructions provided. Promotion requires reviewed profiles and tests |
| 5: richer constraints | SPI/UART routing, multiple buses, interrupts, timers/frequency conflicts, bus capacitance, pull-up combinations, level shifters, power drivers, package memory costs and analog range/calibration |
| 6: applications | Separate high-level behavior schema/driver registry, bounded code templates, functional tests and physical regression fixtures |

## Initial limitations

- Board identification is by exact user-supplied profile ID, not automatic USB discovery.
- Electrical current values combine manufacturer data and clearly marked conservative policy assumptions. Aggregate AVR port groups, transients, regulator thermal conditions and absolute-maximum envelopes are not fully modeled.
- No motors, mains loads, relays, arbitrary external signals, auto level shifters or pin-reservation override for boot/memory.
- Only one I2C bus; no arbitrary custom component schema or live web lookup at runtime.
- DS18B20 is powered mode, one sensor per signal; PWM LEDs share a fixed frequency on S3.
- Firmware is a driver exercise scaffold; arbitrary product behavior remains outside the initial schema.
- Local electrical simulation uses explicit idealized assumptions; it does not emulate MCU firmware or digital protocols. See [simulation models](SIMULATION.md). Compilation and simulation do not establish physical wiring or runtime behavior.

The cached prior chat did not expose its detailed assistant architecture responses. This project follows the user's supplied continuation summary; this roadmap records the implemented design without claiming recovery of unavailable prior text.
