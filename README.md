# GPIO Planner

Picks safe pins for Arduino and ESP32 projects, then draws the wiring and writes matching code.

[![GPIO Planner front page](docs/images/cover.webp)](https://harris-py.github.io/projects/gpio-planner.html)

![Wiring diagram made by GPIO Planner for an Arduino Uno](examples/rendered/uno/wiring.svg)

*Wiring made by GPIO Planner for an Arduino Uno.*

## How it works

1. **Describe the parts.** Give it a list, or let an AI assistant send one through MCP.
2. **Choose pins.** A solver avoids boot pins, clashes and pins that cannot do the job, and explains each choice.
3. **Check.** A separate checker looks at voltage, current and I2C addresses.
4. **Generate.** You get a wiring diagram, a parts list and test firmware from the same plan.
5. **Build.** It can compile the code and simulate the circuit. Uploading always needs a person to approve.

**Built with** Python, MCP, PlatformIO and ngspice.

## Run it

Needs Python 3.11 or newer. On macOS or Linux:

```sh
git clone https://github.com/Harris-py/gpio-planner-mcp.git
cd gpio-planner-mcp
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
gpio-plan generate examples/uno.json
```

The result is a new folder in `generated/`. For Windows, compiling and connecting an AI assistant, see [docs/USAGE.md](docs/USAGE.md).

## Limits

- Generates projects for 6 exact boards and 14 parts. Other catalogue entries are for reference only.
- The code tests each part. It is not a finished application.
- The simulation covers the circuit, not the firmware. Check real wiring before you power it.

## More

[Full details](docs/DETAILS.md) · [Usage](docs/USAGE.md) · [Library](docs/LIBRARY.md) · [Simulation](docs/SIMULATION.md) · [Architecture](docs/ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md)

[MIT License](LICENSE). Toolchains, libraries and linked documents keep their own licences.
