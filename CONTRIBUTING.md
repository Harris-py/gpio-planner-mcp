# Contributing

Install `.[dev,build]`, run `pytest`, `ruff check .`, and `ruff format --check .`. For firmware changes also run `python scripts/check_firmware.py`; it downloads toolchains and never uploads.

New board profiles must specify an exact board revision and module/memory variant, canonical exposed pads, aliases, sources, reserved resources and clear policy limits. New components must specify a real module or a narrow electrical contract, supply and signal requirements, current assumptions, driver generation and diagram mapping. Unknown values must block generation rather than receive an invented default.

Add regression cases for conflicting aliases/requirements and incompatible electrical connections. Test the generated code with the target toolchain. Do not add an MCP upload endpoint or replace local human approval with a model-provided boolean. Keep logs off stdio protocol stdout.

When reporting an issue, include the request, exact board/module/revision, the plan or error, and relevant compile output. Avoid committing credentials, physical device identifiers or generated build caches.

For electrical changes, install `.[dev,simulation]`, install local ngspice, and run `python -m pytest tests/test_simulation.py -q`. Verify independent electrical expectations and update [simulation model assumptions](docs/SIMULATION.md). MCU or digital protocol behavior must not be represented as validated by these circuit scenarios.

See [library extension workflow](docs/LIBRARY.md) before adding or promoting entries. Run `python scripts/export_library.py` after registry changes. Keep schema IDs, support flags, packaged JSON, generated artifacts and compile checks consistent.
