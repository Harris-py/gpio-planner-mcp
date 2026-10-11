import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from gpio_mcp.generate import render_project
from gpio_mcp.models import DesignError, DesignRequest
from gpio_mcp.projects import ProjectStore
from gpio_mcp.simulation import (
    SimulationScenario,
    connected_nodes,
    read_traces,
    render_circuit,
    simulator_executable,
)

ROOT = Path(__file__).resolve().parents[1]


def fixture_design(board, components=None):
    return DesignRequest.model_validate(
        {
            "board": board,
            "components": components
            or [
                {"id": "lamp", "kind": "led"},
                {"id": "button", "kind": "button"},
                {"id": "dial", "kind": "potentiometer"},
            ],
        }
    )


def circuit(request, scenario=None):
    files = render_project(request)
    return render_circuit(
        request,
        json.loads(files["plan.json"]),
        json.loads(files["netlist.json"]),
        scenario or SimulationScenario(),
    )


@pytest.mark.parametrize(
    "scenario",
    [
        {"duration_ms": 0},
        {"duration_ms": float("nan")},
        {"unknown": 1},
        {"leds": {"lamp": {"duty": 1.1}}},
        {"buttons": {"button": []}},
        {"buttons": {"button": [{"time_ms": 1, "pressed": False}]}},
        {"buttons": {"button": [{"time_ms": 0, "pressed": False}, {"time_ms": 40, "pressed": True}]}},
        {"potentiometers": {"dial": [{"time_ms": 0, "position": -0.1}]}},
        {"potentiometers": {"dial": [{"time_ms": 0, "position": 0.5}, {"time_ms": 0, "position": 0.8}]}},
    ],
)
def test_reject_invalid_stimuli(scenario):
    with pytest.raises(ValidationError):
        SimulationScenario.model_validate(scenario)


def test_scenario_controls_require_matching_component():
    for scenario in (
        {"buttons": {"missing": [{"time_ms": 0, "pressed": True}]}},
        {"leds": {"button": {"mode": "on"}}},
        {"leds": {"lamp": {"mode": "pwm"}}},
    ):
        with pytest.raises(DesignError, match="component|PWM"):
            circuit(fixture_design("uno-r3"), SimulationScenario.model_validate(scenario))


def test_bound_pwm_work():
    request = fixture_design("uno-r3", [{"id": "lamp", "kind": "led", "pwm": True}])
    with pytest.raises(DesignError) as exc:
        circuit(
            request,
            SimulationScenario.model_validate(
                {
                    "duration_ms": 2000,
                    "leds": {"lamp": {"mode": "pwm", "frequency_hz": 10000}},
                }
            ),
        )
    assert exc.value.code == "simulation_limit"


def test_spice_nodes_follow_physical_wiring():
    request = fixture_design("uno-r3")
    netlist = json.loads(render_project(request)["netlist.json"])
    nodes = connected_nodes(netlist)
    assert nodes["c_lamp:CATHODE"] == nodes["board:GND"] == "0"
    assert nodes["r_lamp:2"] == nodes["c_lamp:ANODE"]
    assert nodes["r_lamp:1"] != nodes["r_lamp:2"]
    assert nodes["c_dial:WIPER"] not in {nodes["c_dial:HIGH"], nodes["c_dial:LOW"]}
    netlist["connections"][0]["to"] = "absent:1"
    with pytest.raises(DesignError) as exc:
        connected_nodes(netlist)
    assert exc.value.code == "invalid_netlist"


@pytest.mark.parametrize(
    "contents",
    [
        "time trace_0\n0 1\n",
        "time trace_0\n0 1\n0.1 nan\n",
        "time trace_0\n0 1\n0 2\n",
        "time trace_0\n0 1\n0.05 2\n",
        "time unexpected\n0 1\n0.1 2\n",
        "time trace_0\n0 1 2\n0.1 3 4\n",
    ],
)
def test_incomplete_or_invalid_analysis_cannot_pass(tmp_path, contents):
    file = tmp_path / "traces.dat"
    file.write_text(contents)
    with pytest.raises(DesignError):
        read_traces(file, {"signals": [{}], "duration_s": 0.1})


def test_no_backend_returns_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("GPIO_MCP_NGSPICE", str(tmp_path / "missing.exe"))
    store = ProjectStore(tmp_path)
    project = store.create(fixture_design("uno-r3"))
    result = store.simulate(project["project_id"])
    assert not result["ok"] and result["status"] == "unavailable"


def test_zero_exit_without_traces_is_a_failure(tmp_path, monkeypatch):
    store = ProjectStore(tmp_path)
    project = store.create(fixture_design("uno-r3"))
    monkeypatch.setattr("gpio_mcp.simulation.simulator_executable", lambda: "ngspice")
    monkeypatch.setattr("gpio_mcp.simulation.importlib.util.find_spec", lambda _: True)

    def no_analysis(args, path, timeout, log):
        (path / log).write_text("ngspice done")
        return {"ok": True, "status": "passed", "exit_code": 0}

    monkeypatch.setattr("gpio_mcp.projects.run_command", no_analysis)
    monkeypatch.setattr(
        "gpio_mcp.simulation.subprocess.run",
        lambda *a, **kw: type("Version", (), {"stdout": "test", "stderr": ""})(),
    )
    result = store.simulate(project["project_id"])
    assert not result["ok"] and result["error"] == "simulation_failed"


def test_simulation_directory_cannot_hide_build_hooks(tmp_path):
    store = ProjectStore(tmp_path)
    project = store.create(fixture_design("uno-r3"))
    path = Path(project["path"]) / ".simulation" / ("a" * 32)
    path.mkdir(parents=True)
    (path / "extra_script.py").write_text("print('unexpected')")
    with pytest.raises(DesignError) as exc:
        store.verify(project["project_id"])
    assert exc.value.code == "artifact_modified"


@pytest.fixture
def real_ngspice():
    if simulator_executable() is None:
        pytest.skip("Install ngspice console to run electrical integration tests")
    pytest.importorskip("matplotlib")


def run_real(store, request, scenario):
    project = store.create(request)
    result = store.simulate(project["project_id"], scenario)
    assert result["ok"], result
    assert "ngspice-" in result["backend_version"].lower()
    assert result["scope"].startswith("electrical")
    # Simulation artifacts must not invalidate source/build integrity.
    store.verify(project["project_id"])
    rows = read_traces(
        Path(result["path"]) / "traces.dat", json.loads((Path(result["path"]) / "model.json").read_text())
    )
    return result, rows


@pytest.mark.parametrize("board,voltage", [("uno-r3", 5), ("esp32-s3-devkitc-1-v1.1-n8r8", 3.3)])
def test_real_led_matches_independent_shockley_and_ohm_law(real_ngspice, tmp_path, board, voltage):
    request = fixture_design(board, [{"id": "lamp", "kind": "led"}])
    result, _ = run_real(ProjectStore(tmp_path), request, SimulationScenario())
    measurements = result["measurements"]
    actual = measurements["lamp_current"]["final"]
    # Independent scalar root: source = I * (680 series + 25 driver + 5 diode) + N*VT*ln(1+I/IS).
    lower, upper = 0.0, voltage / 710
    vt = 8.617333262e-5 * 300.15
    for _ in range(80):
        mid = (lower + upper) / 2
        predicted_voltage = mid * 710 + 2 * vt * math.log1p(mid / 1e-20)
        if predicted_voltage < voltage:
            lower = mid
        else:
            upper = mid
    assert actual == pytest.approx((lower + upper) / 2, rel=0.002)
    assert measurements["lamp_gpio_voltage"]["final"] == pytest.approx(voltage - 25 * actual, abs=1e-6)
    assert measurements["lamp_led_voltage"]["final"] == pytest.approx(voltage - 705 * actual, abs=1e-6)
    assert measurements[f"rail_{float(voltage)}_current"]["final"] == pytest.approx(actual, abs=1e-8)


@pytest.mark.parametrize("board,voltage", [("uno-r3", 5), ("esp32-s3-devkitc-1-v1.1-n8r8", 3.3)])
def test_real_button_and_analog_changes(real_ngspice, tmp_path, board, voltage):
    request = fixture_design(
        board, [{"id": "button", "kind": "button"}, {"id": "dial", "kind": "potentiometer"}]
    )
    scenario = SimulationScenario.model_validate(
        {
            "duration_ms": 30,
            "buttons": {
                "button": [
                    {"time_ms": 0, "pressed": False},
                    {"time_ms": 10, "pressed": True},
                    {"time_ms": 20, "pressed": False},
                ]
            },
            "potentiometers": {
                "dial": [
                    {"time_ms": 0, "position": 0.2},
                    {"time_ms": 10, "position": 0.8},
                    {"time_ms": 20, "position": 0.5},
                ]
            },
        }
    )
    result, rows = run_real(ProjectStore(tmp_path), request, scenario)
    signals = json.loads((Path(result["path"]) / "model.json").read_text())["signals"]
    indexes = {s["name"]: i + 1 for i, s in enumerate(signals)}
    for seconds, position, pressed in [(0.005, 0.2, False), (0.015, 0.8, True), (0.025, 0.5, False)]:
        row = min(rows, key=lambda r: abs(r[0] - seconds))
        assert row[indexes["dial_voltage"]] == pytest.approx(position * voltage, abs=2e-5)
        assert row[indexes["button_voltage"]] == pytest.approx(0 if pressed else voltage, abs=2e-5)
        expected_load = voltage / 10000 + (
            voltage / (30000 if board == "uno-r3" else 45000) if pressed else 0
        )
        assert row[indexes[f"rail_{float(voltage)}_current"]] == pytest.approx(expected_load, abs=1e-8)


@pytest.mark.parametrize("position", [0, 1])
def test_real_pot_endpoints(real_ngspice, tmp_path, position):
    request = fixture_design("uno-r3", [{"id": "dial", "kind": "potentiometer"}])
    result, _ = run_real(
        ProjectStore(tmp_path),
        request,
        SimulationScenario.model_validate(
            {
                "potentiometers": {"dial": [{"time_ms": 0, "position": position}]},
            }
        ),
    )
    assert result["measurements"]["dial_voltage"]["final"] == pytest.approx(position * 5, abs=1e-6)
    assert result["measurements"]["dial_voltage"]["ideal_adc_final"] == position * 1023


def test_real_pwm_average_scales_with_duty(real_ngspice, tmp_path):
    request = fixture_design("uno-r3", [{"id": "lamp", "kind": "led", "pwm": True}])
    store = ProjectStore(tmp_path)
    on, _ = run_real(store, request, SimulationScenario.model_validate({"leds": {"lamp": {"mode": "on"}}}))
    pwm, _ = run_real(
        store,
        request,
        SimulationScenario.model_validate(
            {
                "duration_ms": 20,
                "leds": {"lamp": {"mode": "pwm", "duty": 0.25, "frequency_hz": 1000}},
            }
        ),
    )
    assert pwm["measurements"]["lamp_current"]["time_weighted_mean"] == pytest.approx(
        on["measurements"]["lamp_current"]["final"] * 0.25, rel=0.01
    )


def test_real_s3_idle_peripheral_loads(real_ngspice, tmp_path):
    request = fixture_design(
        "esp32-s3-devkitc-1-v1.1-n8r8",
        [
            {"id": "sensor", "kind": "ds18b20"},
            {"id": "screen", "kind": "ssd1306-3v3-i2c"},
        ],
    )
    result, _ = run_real(ProjectStore(tmp_path), request, SimulationScenario())
    m = result["measurements"]
    assert m["rail_3.3_current"]["final"] == pytest.approx(0.0315, abs=1e-8)
    for name in ("sensor_dq_voltage", "screen_sda_voltage", "screen_scl_voltage"):
        assert m[name]["final"] == pytest.approx(3.3, abs=1e-7)
    assert any("no OneWire, I2C" in assumption for assumption in result["assumptions"])


def test_real_sensor_library_idle_loads(real_ngspice, tmp_path):
    request = DesignRequest.model_validate_json((ROOT / "examples/sensor-library.json").read_text())
    result, _ = run_real(ProjectStore(tmp_path), request, SimulationScenario())
    # Independent sum of the explicitly qualified module budgets: 10+10+10+10+5+10+5+5+10 mA.
    assert result["measurements"]["rail_3.3_current"]["final"] == pytest.approx(0.075, abs=1e-8)
    assert len([name for name in result["measurements"] if name.endswith("_supply_voltage")]) == 9
    for name, values in result["measurements"].items():
        if name.endswith("_sda_voltage") or name.endswith("_scl_voltage"):
            assert values["final"] == pytest.approx(3.3, abs=1e-6)


@pytest.mark.parametrize("example", ["nano", "mega", "esp32s3-n8", "esp32"])
def test_real_added_board_electrical_models(real_ngspice, tmp_path, example):
    request = DesignRequest.model_validate_json((ROOT / f"examples/{example}.json").read_text())
    result, _ = run_real(ProjectStore(tmp_path), request, SimulationScenario())
    voltage = 5 if example in {"nano", "mega"} else 3.3
    assert result["measurements"]["dial_voltage"]["final"] == pytest.approx(voltage / 2, abs=1e-5)
    assert result["measurements"]["start_voltage"]["final"] == pytest.approx(voltage, abs=1e-6)
