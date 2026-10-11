import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock

import pytest

from gpio_mcp.generate import render_project
from gpio_mcp.models import DesignError, DesignRequest
from gpio_mcp.projects import ProjectStore, interactive_flash

ROOT = Path(__file__).resolve().parents[1]


def test_command_cannot_read_host_protocol_stdin(tmp_path):
    child = [sys.executable, "-c", "import sys; print(len(sys.stdin.read()))"]
    program = (
        "import json; from pathlib import Path; from gpio_mcp.projects import run_command; "
        f"result=run_command({child!r},Path({str(tmp_path)!r}),5,'stdio.log'); "
        "print(json.dumps(result))"
    )
    outer = subprocess.run(
        [sys.executable, "-c", program],
        input='{"jsonrpc":"2.0","method":"tools/call"}\n',
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    result = json.loads(outer.stdout)
    assert result["ok"] and result["output_tail"].strip() == "0"


@pytest.fixture
def uno():
    return DesignRequest.model_validate_json((ROOT / "examples/uno.json").read_text())


def fake_compiled(store, uno):
    generated = store.create(uno)
    path, _, sources = store.verify(generated["project_id"])
    binary = path / ".pio/build/target/firmware.hex"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"test-binary-not-real-firmware")
    (path / "build-result.json").write_text(
        json.dumps({"ok": True, "source_hashes": sources, "binary_hashes": store.binary_hashes(path)})
    )
    return generated


def test_serialization_roundtrip_and_deterministic_generation(uno):
    roundtrip = DesignRequest.model_validate_json(uno.model_dump_json())
    assert render_project(uno) == render_project(roundtrip)


@pytest.mark.parametrize("example", ["uno", "esp32s3"])
def test_diagram_endpoints_and_firmware_agree(example):
    request = DesignRequest.model_validate_json((ROOT / f"examples/{example}.json").read_text())
    files = render_project(request)
    diagram = json.loads(files["netlist.json"])
    plan = json.loads(files["plan.json"])
    parts = {p["id"]: p["type"] for p in diagram["parts"]}
    assert len(parts) == len(diagram["parts"])
    assert diagram["schema_version"] == 1
    assert diagram["format"] == "gpio-planner-wiring"
    terminals = {p["id"]: set(p["pins"]) for p in diagram["parts"]}
    for connection in diagram["connections"]:
        for endpoint in (connection["from"], connection["to"]):
            part, pin = endpoint.split(":")
            assert part in parts
            assert pin in terminals[part]
    code = files["src/main.cpp"]
    assert code == files["sketch/sketch.ino"]
    for signal, pin in plan["assignments"].items():
        assert f"pin_{signal.replace('.', '_')} = {pin};" in code
        assert any(
            f"board:{pin}" in (connection["from"], connection["to"]) for connection in diagram["connections"]
        )
    svg = ET.fromstring(files["wiring.svg"])
    assert len(svg.findall(".//{http://www.w3.org/2000/svg}path")) == len(diagram["connections"])
    assert "GPIO_MCP_READY" in code
    assert "<svg" in files["wiring.svg"]


def test_pullups_and_led_series_resistors_are_present(uno):
    diagram = json.loads(render_project(uno)["netlist.json"])
    parts = {p["id"]: p for p in diagram["parts"]}
    assert parts["r_status"]["properties"]["resistance_ohms"] == 680
    assert parts["r_temperature"]["properties"]["resistance_ohms"] == 4700
    request = DesignRequest.model_validate_json((ROOT / "examples/esp32s3.json").read_text())
    diagram = json.loads(render_project(request)["netlist.json"])
    parts = {p["id"]: p for p in diagram["parts"]}
    assert parts["r_bus_sda"]["properties"]["resistance_ohms"] == 4700
    assert parts["r_bus_scl"]["properties"]["resistance_ohms"] == 4700
    assert "qio_opi" in render_project(request)["platformio.ini"]


def test_file_tampering_extra_code_and_traversal_rejected(tmp_path, uno):
    store = ProjectStore(tmp_path)
    generated = store.create(uno)
    project_id = generated["project_id"]
    path, _, _ = store.verify(project_id)
    source = path / "src/main.cpp"
    original = source.read_bytes()
    source.write_bytes(original + b"\n//edited")
    with pytest.raises(DesignError) as exc:
        store.verify(project_id)
    assert exc.value.code == "artifact_modified"
    source.write_bytes(original)
    (path / "src/extra.cpp").write_text("//extra")
    with pytest.raises(DesignError):
        store.verify(project_id)
    with pytest.raises(DesignError):
        store.path("../elsewhere")


def test_flash_requires_successful_matching_build(tmp_path, uno):
    store = ProjectStore(tmp_path)
    generated = store.create(uno)
    with pytest.raises(DesignError) as exc:
        store.prepare_flash(generated["project_id"], "COM5")
    assert exc.value.code == "compile_required"
    compiled = fake_compiled(store, uno)
    result = store.prepare_flash(compiled["project_id"], "COM5")
    assert result["status"] == "approval_required"
    other = store.prepare_flash(compiled["project_id"], "COM6")
    assert result["review"]["review_digest"] != other["review"]["review_digest"]
    (Path(compiled["path"]) / ".pio/build/target/firmware.hex").write_bytes(b"changed")
    with pytest.raises(DesignError) as exc:
        store.prepare_flash(compiled["project_id"], "COM5")
    assert exc.value.code == "artifact_modified"


def test_noninteractive_flash_never_spawns_upload(tmp_path, uno, monkeypatch):
    store = ProjectStore(tmp_path)
    generated = fake_compiled(store, uno)
    runner = Mock()
    monkeypatch.setattr("gpio_mcp.projects.run_command", runner)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(DesignError) as exc:
        interactive_flash(store, generated["project_id"], "COM5")
    assert exc.value.code == "human_approval_required"
    runner.assert_not_called()


def test_cancelled_approval_never_uploads(tmp_path, uno, monkeypatch):
    store = ProjectStore(tmp_path)
    generated = fake_compiled(store, uno)
    runner = Mock()
    monkeypatch.setattr("gpio_mcp.projects.run_command", runner)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert interactive_flash(store, generated["project_id"], "COM5")["status"] == "cancelled"
    runner.assert_not_called()


def test_stale_approval_rejected_before_upload(tmp_path, uno, monkeypatch):
    store = ProjectStore(tmp_path)
    generated = fake_compiled(store, uno)
    project_id = generated["project_id"]
    phrase = (
        f"FLASH {project_id} COM5 {store.prepare_flash(project_id, 'COM5')['review']['review_digest'][:12]}"
    )
    runner = Mock()
    monkeypatch.setattr("gpio_mcp.projects.run_command", runner)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)

    def change_binary(_):
        (Path(generated["path"]) / ".pio/build/target/firmware.hex").write_bytes(b"changed")
        return phrase

    monkeypatch.setattr("builtins.input", change_binary)
    with pytest.raises(DesignError):
        interactive_flash(store, project_id, "COM5")
    runner.assert_not_called()


def test_successful_mock_approval_uploads_without_rebuild(tmp_path, uno, monkeypatch):
    store = ProjectStore(tmp_path)
    generated = fake_compiled(store, uno)
    project_id = generated["project_id"]
    phrase = (
        f"FLASH {project_id} COM5 {store.prepare_flash(project_id, 'COM5')['review']['review_digest'][:12]}"
    )
    runner = Mock(return_value={"ok": True})
    monkeypatch.setattr("gpio_mcp.projects.run_command", runner)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: phrase)
    assert interactive_flash(store, project_id, "COM5")["ok"]
    args = runner.call_args.args[0]
    assert "nobuild" in args and "upload" in args and args[-1] == "COM5"


def test_failed_compile_invalidates_previous_success(tmp_path, uno, monkeypatch):
    store = ProjectStore(tmp_path)
    generated = fake_compiled(store, uno)
    monkeypatch.setattr("gpio_mcp.projects.run_command", lambda *a: {"ok": False, "status": "failed"})
    monkeypatch.setattr("gpio_mcp.projects.importlib.util.find_spec", lambda _: True)
    assert not store.compile(generated["project_id"])["ok"]
    with pytest.raises(DesignError) as exc:
        store.prepare_flash(generated["project_id"], "COM5")
    assert exc.value.code == "compile_required"


@pytest.mark.parametrize("port", ["--help", "COM0", "COM5;anything", "../device", "", "/dev/../etc/passwd"])
def test_flash_port_injection_rejected(tmp_path, port):
    with pytest.raises(DesignError) as exc:
        ProjectStore(tmp_path).prepare_flash("a" * 32, port)
    assert exc.value.code == "invalid_port"
