# Desk Buddy verification — 2026-10-11

The reference design and both firmware builds passed the checks below. No physical
board or exact sensor/display breakout was connected, verified or flashed.

| Check | Result | Evidence |
| --- | --- | --- |
| Live MCP plan and independent validation | Passed; no pin/address conflicts | `mcp-results.json`, `hardware/plan.json` |
| Live MCP negative checks | GPIO 35, GPIO 19 and button/SDA ownership conflict all rejected | `native-conflict-checks.json` |
| MCP-generated diagnostic compilation | Passed with pinned PlatformIO platform/libraries | `diagnostic-compile.txt`, `diagnostic-build-result.json` |
| Custom animated face application compilation | Passed; 19,652 bytes RAM and 321,673 bytes flash | `firmware-compile.txt`, `build-manifest.json` |
| Local ngspice 41 electrical scenario | Passed; 1,042 transient samples over 500 ms | `../simulation/report.html`, CSV, circuit and model files |
| Reproducible design/artifact checks | 10 tests passed, including 16 excluded-pin subcases | `test_design.py`, `design-test.txt` |

The 10 tests verify the delivered map independently, reject excluded pins and bus
ownership conflicts, reject 5 V direct wiring and duplicate I2C addresses, reject
missing signals, check application pins/addresses against the MCP plan, preserve
pinned build configuration, check the netlist and assert simulated button voltages.

The scenario begins released, presses the button at 100 ms and releases at 300 ms.
At 50/200/400 ms the button voltage was approximately 3.3 V / 0 V / 3.3 V. The idle
SDA/SCL nodes remained approximately 3.3 V. Modeled external rail current ranged
from 45.000 to 45.073 mA; these are ideal constant-load model results, not hardware
measurements. The solver's 46.852 mA is a separate conservative peripheral reservation.

Compilation verifies build compatibility, not runtime behavior. Simulation does
not execute ESP32 instructions, I2C protocols, sensor conversions, display animation,
button debounce or USB/regulator behavior. MCU consumption and actual module load
transients are excluded. Application button behavior and sensor readings remain
unverified on physical hardware.

The managed MCP project ID is `d36d8c8a11f7422a8e2676c029298707`. Its generated source
was left unchanged. The custom application lives separately in `firmware` and was
compiled directly with PlatformIO using the same solved mapping and pinned dependencies.
The source manifest identifies that application's exact compiled inputs and artifacts.

## Remaining physical checks

- Confirm actual board revision/memory variant and module schematics/part numbers.
- Resolve module reset requirements, I2C straps and existing pull-ups against the profile.
- Inspect unpowered continuity and then verify real rail voltages/current/temperature.
- Obtain user approval for the real board, real port and exact firmware before uploading.
- After an approved upload, confirm the device addresses and sensor identities, taps,
  holds, missing-device indications, light response, dimming and wake behavior.
- Measure actual module/mounting dimensions before producing enclosure CAD.

Build binaries are omitted from Git; their SHA-256 values remain in the manifest. Rebuild locally to produce upload artifacts.
