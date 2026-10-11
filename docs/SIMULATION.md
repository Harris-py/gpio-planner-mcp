# Local electrical simulation

`gpio-plan simulate PROJECT_ID` and the MCP `simulate_project` tool run **ngspice locally**. The electrical circuit comes from the same native netlist as the wiring diagram. No account or hosted simulation service is required. The backend is an optional separate installation, not bundled in this MIT source archive.

This is a **scenario-driven electrical model**. It solves component voltages and currents; it does not execute Arduino firmware, emulate an ESP32/ATmega CPU, produce real sensor readings, decode OneWire/I2C, or verify application behavior. Compilation remains a separate check.

## Installation

Install the Python plotting extra:

```sh
python -m pip install -e '.[simulation]'
```

Install ngspice using the [official downloads/packages](https://ngspice.sourceforge.io/download.html). Use the **console executable**, particularly `ngspice_con.exe` on Windows. Keep its companion files with the distribution. The current official Windows package includes both GUI and console programs. Versions 41+ are the initial compatibility target; the local validation used 41. A newer package still needs the integration checks below.

PowerShell, with the path to your actual installation:

```powershell
$env:GPIO_MCP_NGSPICE = 'C:\tools\ngspice\Spice64\bin\ngspice_con.exe'
& $env:GPIO_MCP_NGSPICE --version
.venv\Scripts\gpio-plan.exe simulate PROJECT_ID --scenario examples/electrical-scenario.json
```

Alternatively, install using conda-forge's `ngspice-exe` package in an existing Conda environment. Ubuntu/Debian provide `sudo apt install ngspice`; macOS/Homebrew provides `brew install ngspice`. If its console program is on PATH, no environment override is needed. No automatic system-wide installation occurs.

For an MCP host, set `GPIO_MCP_NGSPICE` in the server's environment alongside `GPIO_MCP_PROJECT_ROOT`. Install `[simulation]` in the same Python environment that runs the server. The tool does not accept an executable path or raw SPICE text from the model.

## First scenario

Generate either `examples/uno.json` or `examples/esp32s3.json`, then use the returned ID:

```sh
gpio-plan simulate PROJECT_ID --scenario examples/electrical-scenario.json
```

The supplied 40 ms example presses `start` between 10 and 25 ms, moves `dial` from 20% to 80% at 15 ms and to 50% at 30 ms, and drives `status` with 50% duty at **250 Hz** for a legible demonstration. That chosen frequency belongs to this electrical scenario. It does not change generated firmware, whose S3 PWM is 5 kHz and Uno uses its Arduino timer defaults.

Omit `--scenario` to use defaults: 40 ms, buttons open, pots at midpoint, non-PWM LEDs on, PWM LEDs at 128/255 duty with 490/980 Hz on Uno or 5 kHz on S3. These are selected stimuli, not behavior observed from the sketch.

MCP arguments are structured JSON:

```json
{
  "project_id": "ID_RETURNED_BY_GENERATION",
  "scenario": {
    "duration_ms": 20,
    "leds": {"status": {"mode": "pwm", "duty": 0.25, "frequency_hz": 1000}},
    "buttons": {"start": [{"time_ms": 0, "pressed": true}]},
    "potentiometers": {"dial": [{"time_ms": 0, "position": 0.75}]}
  }
}
```

Controls use component IDs from the design and must match their kind. LED modes are `on`, `off`, or `pwm`; PWM requires the design's `pwm: true`. `duty` and `frequency_hz` apply only to PWM. Button and potentiometer event lists start at time zero, strictly increase, and have at most 64 events. Position is 0..1. Changes use a 1 microsecond transition; buttons use a voltage-controlled switch without bounce. Runs are bounded to 1..2000 ms, at most 2000 PWM cycles, 200,000 output rows and a 60-second backend timeout. Invalid or excessive scenarios return an error. See `simulation.schema.json`.

## Output

Each run receives a unique folder at `generated/PROJECT_ID/.simulation/RUN_ID/`:

| File | Purpose |
| --- | --- |
| `scenario.json`, `model.json` | Input stimuli, terminal-to-node mapping, measured signals and explicit assumptions |
| `circuit.cir` | Reviewable generated SPICE circuit with embedded transient analysis |
| `ngspice.log`, `traces.dat` | Backend diagnostic output and full numerical samples |
| `traces.csv` | Time in seconds, voltages in V, currents in A |
| `waveforms.svg`, `waveforms.png` | Voltage/current plots; plot currents use mA |
| `report.html` | Local browser report with plots, measurements and model assumptions |
| `result.json` | Success/failure, source/scenario/circuit hashes, backend version, sample count, measurements |

Open `report.html` in a browser. All assets are local. Measurements report min, max, final and time-weighted mean using trapezoidal integration on ngspice's adaptive time grid. Potentiometers also report an ideal final ADC code. Compilation is not required to simulate, and successful simulation does not authorize flashing.

Only finite, correctly shaped, strictly increasing traces covering the full requested duration count as successful. A zero process exit code alone does not count: ngspice errors, missing traces, incomplete analyses and project mutation produce failure. Each run has its own directory so a failed attempt cannot reuse earlier samples.

## Models and limits

| Element | Initial model |
| --- | --- |
| Supply / GPIO | Ideal nominal rail; GPIO source with 25 ohm series resistance |
| Red LED | Illustrative diode: IS=1e-20 A, N=2, RS=5 ohm, CJO=10 pF; actual generated series resistor |
| Button | Internal pull-up 30k Uno / 45k S3, switch 0.1 ohm on / 1e12 ohm off |
| Potentiometer / ADC | 10k linear divider, 0.001 ohm endpoint floor, ADC input 1 Gohm plus 10 pF |
| DS18B20 | Constant 1.5 mA supply load and generated 4.7k DQ pull-up; idle bus |
| SSD1306 module | Constant assumed 30 mA load and shared generated 4.7k bus pull-ups; idle bus |

These nominal/illustrative models are engineering assumptions, not characterized device models. Temperature is fixed at 27 C. GPIO sources account for output current in the rail budget; rail traces exclude MCU quiescent current, driver/regulator losses and other onboard circuitry. Brief negative LED current can occur from modeled capacitance during switching. Power-up, brownout, damage, thermal behavior, tolerances, bounce, bus transactions, ADC sample-and-hold and calibration are outside this first model. Ideal ADC mapping assumes full-scale at the logic rail (10-bit AVR / 12-bit ESP32); it is not a prediction of a physical ESP32's calibrated ADC.

Electrical planning still uses its conservative tolerances and policies independently of the simulator. A nominal simulation result never relaxes those constraints. Arbitrary SPICE imports and arbitrary externally supplied voltage sources are outside the initial schema.

## Reproduce checks

With ngspice installed and `[dev,simulation]` extras:

```sh
python -m pytest tests/test_simulation.py -q
```

The real-backend tests compare LED current to an independent Shockley/Ohm-law root, verify GPIO and LED voltage drops, check button and divider voltages over time, check both potentiometer endpoints, compare PWM average current against DC duty scaling, and verify peripheral idle loads. Without a backend, numerical integration tests are explicitly skipped; input, artifact and failure-handling tests still run. CI includes a separate Ubuntu job installing ngspice.

References: [ngspice transient tutorial](https://ngspice.sourceforge.io/ngspice-tutorial.html), [ngspice manual](https://ngspice.sourceforge.io/docs.html), [conda-forge executable package](https://anaconda.org/conda-forge/ngspice-exe). Third-party ngspice and matplotlib retain their own licenses.


The expanded [hardware library](LIBRARY.md) supplies board-specific PWM/ADC/pull-up defaults. Its nine new I2C sensors simulate nominal profile-current loads and shared idle bus pull-ups; their measurement values and sensor protocols are not simulated.
