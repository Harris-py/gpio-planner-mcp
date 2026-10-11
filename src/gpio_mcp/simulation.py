"""Local ngspice electrical scenarios derived from the generated physical netlist.

No MCU, firmware or digital peripheral protocol is executed by this module.
"""

import csv
import html
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from .catalog import COMPONENTS, board_profile
from .generate import json_text
from .models import DesignError, StrictModel

SIMULATION_FILES = {
    "scenario.json",
    "model.json",
    "circuit.cir",
    "ngspice.log",
    "traces.dat",
    "traces.csv",
    "result.json",
    "waveforms.svg",
    "waveforms.png",
    "report.html",
}


class LEDDrive(StrictModel):
    mode: Literal["on", "off", "pwm"] = "on"
    duty: float = Field(default=0.5, ge=0, le=1)
    frequency_hz: float = Field(default=1000, ge=1, le=10000)


class ButtonEvent(StrictModel):
    time_ms: float = Field(ge=0, le=2000)
    pressed: bool


class PotEvent(StrictModel):
    time_ms: float = Field(ge=0, le=2000)
    position: float = Field(ge=0, le=1)


class SimulationScenario(StrictModel):
    duration_ms: float = Field(default=40, ge=1, le=2000)
    leds: dict[str, LEDDrive] = Field(default_factory=dict, max_length=20)
    buttons: dict[str, list[ButtonEvent]] = Field(default_factory=dict, max_length=20)
    potentiometers: dict[str, list[PotEvent]] = Field(default_factory=dict, max_length=20)

    @model_validator(mode="after")
    def check_events(self):
        for mapping in (self.buttons, self.potentiometers):
            for key, events in mapping.items():
                if not 1 <= len(events) <= 64 or events[0].time_ms != 0:
                    raise ValueError(f"{key}: use 1..64 events, starting at time_ms 0")
                previous = -1.0
                for event in events:
                    if event.time_ms >= self.duration_ms or event.time_ms <= previous:
                        raise ValueError(f"{key}: event times must increase and precede duration_ms")
                    if previous >= 0 and event.time_ms - previous < 0.002:
                        raise ValueError(f"{key}: leave at least 0.002 ms between changes")
                    previous = event.time_ms
        return self


def simulator_executable():
    """Executable selection belongs to the local server environment, never a tool argument."""
    configured = os.environ.get("GPIO_MCP_NGSPICE")
    if configured:
        path = Path(configured).expanduser()
        return str(path.resolve()) if path.is_file() else None
    return shutil.which("ngspice_con") or shutil.which("ngspice")


def connected_nodes(netlist):
    """Collapse actual connected terminals; component internal terminals remain distinct."""
    parents = {f"{p['id']}:{pin}": f"{p['id']}:{pin}" for p in netlist["parts"] for pin in p["pins"]}

    def find(key):
        if key not in parents:
            raise DesignError("invalid_netlist", "Wire references an absent terminal", {"terminal": key})
        if parents[key] != key:
            parents[key] = find(parents[key])
        return parents[key]

    for wire in netlist["connections"]:
        a, b = find(wire["from"]), find(wire["to"])
        parents[b] = a
    ground = find("board:GND")
    roots = sorted({find(key) for key in parents} - {ground})
    names = {root: f"n{i}" for i, root in enumerate(roots, 1)}
    names[ground] = "0"
    return {terminal: names[find(terminal)] for terminal in parents}


def _pwl(events, attribute, duration_ms):
    points = [(0.0, float(getattr(events[0], attribute)))]
    previous = points[0][1]
    for event in events[1:]:
        t = event.time_ms / 1000
        value = float(getattr(event, attribute))
        points += [(t, previous), (min(t + 1e-6, duration_ms / 1000), value)]
        previous = value
    points.append((duration_ms / 1000, previous))
    return "PWL(" + " ".join(f"{t:.12g} {v:.12g}" for t, v in points) + ")"


def render_circuit(request, plan, netlist, scenario):
    board = board_profile(request.board)
    components = {c.id: c for c in request.components}
    for mapping, kind in (
        (scenario.leds, "led"),
        (scenario.buttons, "button"),
        (scenario.potentiometers, "potentiometer"),
    ):
        for key in mapping:
            if key not in components or components[key].kind != kind:
                raise DesignError(
                    "invalid_scenario",
                    "Scenario control must name a matching component",
                    {"component": key, "expected_kind": kind},
                )
    nodes = connected_nodes(netlist)
    n = nodes.__getitem__
    logic = board["logic_v"]
    rail = n(f"board:{board['rails'][str(float(logic))]['pin']}")
    assumptions = [
        "Electrical scenario only: compiled firmware and MCU instructions are not executed.",
        "Ideal nominal supplies; GPIO drive resistance 25 ohm; ambient 27 C.",
        "Rail currents include modeled external loads and GPIO output currents; MCU quiescent current, "
        "driver losses, regulator losses and unmodeled onboard parts are excluded.",
        "Illustrative red LED Shockley model: IS=1e-20 A, N=2, RS=5 ohm, CJO=10 pF; not fitted to a part.",
        "Button pull-up is nominal 30k Uno / 45k S3, switch 0.1 ohm on / 1e12 ohm off; no bounce.",
        "Potentiometer is 10k linear with 0.001 ohm endpoint floor; ADC input 1 Gohm + 10 pF.",
        "Sensor and OLED are constant power-supply current loads with idle released digital pins; "
        "no OneWire, I2C, temperature, display or firmware behavior is simulated.",
        "ADC codes use ideal full-scale logic voltage and 10/12 bits; no calibration or attenuation model.",
    ]
    lines = [
        "GPIO Planner electrical scenario",
        ".temp 27",
        ".options reltol=1e-5 abstol=1e-12",
        ".model red_led D(IS=1e-20 N=2 RS=5 CJO=10p)",
        ".model button_sw SW(Ron=0.1 Roff=1e12 Vt=0.5 Vh=0)",
    ]
    signals = []

    def trace(label, vector, unit, role):
        signals.append({"name": label, "vector": vector, "unit": unit, "role": role})

    for voltage, info in sorted(board["rails"].items()):
        name = "Vrail_" + voltage.replace(".", "_")
        lines.append(f"{name} {n('board:' + info['pin'])} 0 {float(voltage):g}")
        trace(f"rail_{voltage}_current", f"-i({name.lower()})", "A", "supply_current")
    for part in netlist["parts"]:
        if part["type"] == "resistor":
            pid = part["id"]
            lines.append(f"R{pid} {n(pid + ':1')} {n(pid + ':2')} {part['properties']['resistance_ohms']:g}")
    max_frequency = 0.0
    for c in request.components:
        pid = "c_" + c.id
        if c.kind == "led":
            default_frequency = (
                980 if plan["assignments"][c.id + ".A"] in board["pwm_980_pins"] else board["pwm_default_hz"]
            )
            drive = scenario.leds.get(
                c.id, LEDDrive(mode="pwm" if c.pwm else "on", duty=128 / 255, frequency_hz=default_frequency)
            )
            pin = n("board:" + plan["assignments"][c.id + ".A"])
            source = f"Vdrive_{c.id}"
            waveform = f"{logic:g}" if drive.mode == "on" else "0"
            if drive.mode == "pwm":
                if not c.pwm:
                    raise DesignError(
                        "invalid_scenario", "PWM control requires a PWM LED", {"component": c.id}
                    )
                max_frequency = max(max_frequency, drive.frequency_hz)
                if drive.duty in (0, 1):
                    waveform = f"{logic * drive.duty:g}"
                else:
                    period = 1 / drive.frequency_hz
                    # Small but resolvable edges; plateau length preserves the requested high-time.
                    edge = min(1e-6, period * min(drive.duty, 1 - drive.duty) / 10)
                    width = period * drive.duty - edge
                    waveform = f"PULSE(0 {logic:g} 0 {edge:.12g} {edge:.12g} {width:.12g} {period:.12g})"
            lines += [
                f"{source} drv_{c.id} 0 {waveform}",
                f"Rdrive_{c.id} drv_{c.id} {pin} 25",
                f"Bbudget_{c.id} {rail} 0 I=-I({source})",
                f"D{c.id} {n(pid + ':ANODE')} {n(pid + ':CATHODE')} red_led",
            ]
            trace(c.id + "_gpio_voltage", f"v({pin})", "V", "gpio_output")
            anode, cathode = n(pid + ":ANODE"), n(pid + ":CATHODE")
            led_voltage = f"v({anode})" if cathode == "0" else f"v({anode})-v({cathode})"
            trace(c.id + "_led_voltage", led_voltage, "V", "led")
            trace(c.id + "_current", f"-i({source.lower()})", "A", "led_current")
        elif c.kind == "button":
            pin = n(pid + ":1")
            events = scenario.buttons.get(c.id, [ButtonEvent(time_ms=0, pressed=False)])
            lines += [
                f"Rpull_{c.id} {rail} {pin} {board['internal_pullup_ohms']}",
                f"Vcontrol_{c.id} control_{c.id} 0 {_pwl(events, 'pressed', scenario.duration_ms)}",
                f"S{c.id} {pin} {n(pid + ':2')} control_{c.id} 0 button_sw",
            ]
            trace(c.id + "_voltage", f"v({pin})", "V", "button_input")
        elif c.kind == "potentiometer":
            hi, lo, w = (n(pid + ":" + x) for x in ("HIGH", "LOW", "WIPER"))
            events = scenario.potentiometers.get(c.id, [PotEvent(time_ms=0, position=0.5)])
            lines += [
                f"Vposition_{c.id} pos_{c.id} 0 {_pwl(events, 'position', scenario.duration_ms)}",
                f"Bhi_{c.id} {hi} {w} I=V({hi},{w})/(10000*(1-V(pos_{c.id}))+0.001)",
                f"Blo_{c.id} {w} {lo} I=V({w},{lo})/(10000*V(pos_{c.id})+0.001)",
                f"Radc_{c.id} {w} 0 1e9",
                f"Cadc_{c.id} {w} 0 10p",
            ]
            trace(c.id + "_voltage", f"v({w})", "V", "analog_input")
        else:
            voltage = plan["supplies_v"][c.id]
            supply = "VDD" if c.kind == "ds18b20" else "VCC"
            current = COMPONENTS[c.kind]["max_current_ma"] / 1000
            lines.append(f"Iload_{c.id} {n(pid + ':' + supply)} {n(pid + ':GND')} {current:g}")
            for role in ["DQ"] if c.kind == "ds18b20" else ["SDA", "SCL"]:
                node = n(pid + ":" + role)
                lines.append(f"Rleak_{c.id}_{role} {node} 0 1e12")
                trace(c.id + "_" + role.lower() + "_voltage", f"v({node})", "V", "idle_bus")
            trace(c.id + "_supply_voltage", f"v({n(pid + ':' + supply)})", "V", "supply")
            assumptions.append(f"{c.id}: {current * 1000:g} mA constant load at {voltage:g} V.")
    duration = scenario.duration_ms / 1000
    if max_frequency * duration > 2000:
        raise DesignError("simulation_limit", "Limit each run to at most 2000 PWM cycles; reduce duration")
    step = min(duration / 1000, 1 / (max_frequency * 30) if max_frequency else duration / 1000)
    lines += [
        ".control",
        "set wr_singlescale",
        "set wr_vecnames",
        "set numdgt=17",
        f"tran {step:.12g} {duration:.12g} 0 {step:.12g}",
    ]
    for i, signal in enumerate(signals):
        lines.append(f"let trace_{i} = {signal['vector']}")
    lines += [
        "wrdata traces.dat " + " ".join(f"trace_{i}" for i in range(len(signals))),
        "quit",
        ".endc",
        ".end",
        "",
    ]
    return "\n".join(lines), {
        "signals": signals,
        "terminal_nodes": nodes,
        "assumptions": assumptions,
        "duration_s": duration,
        "maximum_step_s": step,
        "logic_v": logic,
        "adc_bits": board["adc_bits"],
    }


def read_traces(path, model):
    """ngspice may exit successfully after an analysis error; validate the actual numerical output."""
    if not path.is_file() or path.stat().st_size > 80_000_000:
        raise DesignError("simulation_failed", "Simulator produced no bounded trace file")
    rows = []
    with path.open(encoding="utf-8") as file:
        header = next(file, "").split()
        expected = ["time"] + [f"trace_{i}" for i in range(len(model["signals"]))]
        if header != expected:
            raise DesignError("simulation_failed", "Unexpected simulator trace columns")
        for line in file:
            try:
                row = [float(value) for value in line.split()]
            except ValueError as exc:
                raise DesignError("simulation_failed", "Non-numeric simulator output") from exc
            if len(row) != len(expected) or not all(math.isfinite(value) for value in row):
                raise DesignError("simulation_failed", "Incomplete or non-finite simulator output")
            if rows and row[0] <= rows[-1][0]:
                raise DesignError("simulation_failed", "Simulator time did not increase")
            rows.append(row)
            if len(rows) > 200_000:
                raise DesignError("simulation_limit", "Simulator produced too many samples")
    duration = model["duration_s"]
    if len(rows) < 2 or rows[0][0] != 0 or abs(rows[-1][0] - duration) > max(1e-12, duration * 1e-6):
        raise DesignError("simulation_failed", "Transient analysis did not cover the requested interval")
    return rows


def write_report(path, model, rows):
    # Use a standard scientific plotting library; no remote resources or browser service.
    from matplotlib.backends.backend_svg import FigureCanvasSVG
    from matplotlib.figure import Figure

    signals = model["signals"]
    times = [row[0] for row in rows]
    summaries = {}
    with (path / "traces.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s"] + [s["name"] + "_" + s["unit"] for s in signals])
        writer.writerows(rows)
    figure = Figure(figsize=(11, 7), layout="constrained")
    axes = figure.subplots(2, 1, sharex=True)
    curves = {}
    for signal in signals:
        curves.setdefault((signal["vector"], signal["unit"]), []).append(signal["name"])
    for index, signal in enumerate(signals, 1):
        values = [row[index] for row in rows]
        mean = (
            sum((a + b) / 2 * (t1 - t0) for a, b, t0, t1 in zip(values, values[1:], times, times[1:]))
            / model["duration_s"]
        )
        summary = {
            "unit": signal["unit"],
            "minimum": min(values),
            "maximum": max(values),
            "time_weighted_mean": mean,
            "final": values[-1],
        }
        if signal["role"] == "analog_input":
            scale = (2 ** model["adc_bits"] - 1) / model["logic_v"]
            summary["ideal_adc_final"] = round(max(0, min(2 ** model["adc_bits"] - 1, values[-1] * scale)))
        summaries[signal["name"]] = summary
        aliases = curves[(signal["vector"], signal["unit"])]
        if signal["name"] != aliases[0]:
            continue  # CSV/table retain each signal; plot shared electrical nodes once.
        label = signal["name"] + (f" (+{len(aliases) - 1} shared)" if len(aliases) > 1 else "")
        axis = axes[0] if signal["unit"] == "V" else axes[1]
        factor = 1 if signal["unit"] == "V" else 1000
        axis.plot([t * 1000 for t in times], [v * factor for v in values], label=label, linewidth=1)
    axes[0].set_ylabel("Voltage (V)")
    voltages = [s for s in summaries.values() if s["unit"] == "V"]
    # Show the voltage scale directly, including zero, for nearly constant rails.
    axes[0].set_ylim(
        min(0, min((s["minimum"] for s in voltages), default=0)) * 1.1,
        max(model["logic_v"], max((s["maximum"] for s in voltages), default=0)) * 1.1,
    )
    axes[1].set_ylabel("Current (mA)")
    axes[1].set_xlabel("Time (ms)")
    for axis in axes:
        axis.grid(alpha=0.25)
        if axis.lines:
            axis.legend(fontsize=7, loc="upper left", ncols=2)
    figure.suptitle("Local electrical scenario — idealized models")
    FigureCanvasSVG(figure).print_svg(str(path / "waveforms.svg"))
    figure.savefig(path / "waveforms.png", dpi=140)
    table = "".join(
        "<tr><td>"
        + html.escape(name)
        + "</td><td>"
        + s["unit"]
        + "</td>"
        + "".join(f"<td>{s[key]:.6g}</td>" for key in ("minimum", "maximum", "time_weighted_mean", "final"))
        + "</tr>"
        for name, s in summaries.items()
    )
    assumptions = "".join("<li>" + html.escape(a) + "</li>" for a in model["assumptions"])
    report = (
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>Electrical simulation</title>"
        "<style>body{font:16px system-ui;max-width:1100px;margin:30px auto;padding:16px}"
        "img{width:100%}table{border-collapse:collapse}td,th{padding:8px;border:1px solid #bbb}"
        "h1{font-size:28px}</style><h1>Local electrical simulation</h1>"
        "<p>Scenario-driven voltages and currents. Firmware execution is outside this model.</p>"
        "<img src='waveforms.svg' alt='Voltage and current traces'><h2>Measurements</h2>"
        "<table><tr><th>Signal</th><th>Unit</th><th>Min</th><th>Max</th><th>Time mean</th>"
        "<th>Final</th></tr>"
        + table
        + "</table><h2>Model assumptions</h2><ul>"
        + assumptions
        + "</ul><p><a href='traces.csv'>Download samples</a> · <a href='circuit.cir'>SPICE circuit</a> · "
        "<a href='scenario.json'>Scenario</a></p></html>"
    )
    (path / "report.html").write_text(report, encoding="utf-8")
    return summaries


def simulate(store, project_id, scenario=None):
    from .projects import digest, run_command

    scenario = scenario or SimulationScenario()
    path, request, sources = store.verify(project_id)
    plan = json.loads((path / "plan.json").read_text(encoding="utf-8"))
    netlist = json.loads((path / "netlist.json").read_text(encoding="utf-8"))
    circuit, model = render_circuit(request, plan, netlist, scenario)
    executable = simulator_executable()
    if not executable:
        return {
            "ok": False,
            "status": "unavailable",
            "message": "Install ngspice console and set GPIO_MCP_NGSPICE to its executable, "
            "or add it to PATH.",
        }
    if importlib.util.find_spec("matplotlib") is None:
        return {"ok": False, "status": "unavailable", "message": "Install the project [simulation] extra."}
    run_id = uuid.uuid4().hex
    target = path / ".simulation" / run_id
    target.mkdir(parents=True, exist_ok=False)
    (target / "circuit.cir").write_text(circuit, encoding="ascii", newline="\n")
    (target / "model.json").write_text(json_text(model), encoding="utf-8")
    (target / "scenario.json").write_text(json_text(scenario.model_dump()), encoding="utf-8")
    result = run_command([executable, "-n", "-b", "circuit.cir"], target, 60, "ngspice.log")
    try:
        version = subprocess.run(
            [executable, "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=5,
            shell=False,
        )
        version_text = (version.stdout + version.stderr).strip()[:2000]
    except (OSError, subprocess.TimeoutExpired):
        version_text = "unavailable"
    result.update(
        {
            "run_id": run_id,
            "path": str(target),
            "source_hashes": sources,
            "circuit_sha256": digest(circuit.encode()),
            "backend": "ngspice",
            "backend_version": version_text,
            "scenario_sha256": digest(json_text(scenario.model_dump()).encode()),
            "scope": "electrical scenario; no firmware or digital protocol execution",
        }
    )
    if result["ok"]:
        try:
            log = (target / "ngspice.log").read_text(encoding="utf-8")
            if re.search(r"(?im)^\s*(?:error:|fatal|tran simulation\(s\) aborted)", log):
                raise DesignError("simulation_failed", "ngspice reported an analysis error")
            rows = read_traces(target / "traces.dat", model)
            _, _, current = store.verify(project_id)
            if current != sources:
                raise DesignError("artifact_modified", "Project changed during simulation")
            result.update(
                {
                    "samples": len(rows),
                    "measurements": write_report(target, model, rows),
                    "report": str(target / "report.html"),
                    "plot": str(target / "waveforms.svg"),
                    "preview": str(target / "waveforms.png"),
                    "csv": str(target / "traces.csv"),
                    "assumptions": model["assumptions"],
                }
            )
        except DesignError as exc:
            result.update({"ok": False, "status": "failed", "error": exc.code, "message": str(exc)})
        except (OSError, ValueError) as exc:
            result.update({"ok": False, "status": "failed", "message": str(exc)})
    (target / "result.json").write_text(json_text(result), encoding="utf-8")
    return result
