import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from gpio_mcp.catalog import (
    BOARDS,
    COMPONENTS,
    REFERENCE_BOARDS,
    REFERENCE_COMPONENTS,
    board_profile,
    canonical_pin,
    component_profile,
)
from gpio_mcp.drivers import DRIVERS
from gpio_mcp.generate import render_project
from gpio_mcp.library import board_entry, component_entry, search_library
from gpio_mcp.models import BoardId, DesignError, DesignRequest, Kind
from gpio_mcp.solver import solve, validate_assignment

S3 = "esp32-s3-devkitc-1-v1.1-n8r8"
ROOT = Path(__file__).resolve().parents[1]


def test_registry_support_flags_and_schema_match():
    assert set(get_args(BoardId)) == set(BOARDS)
    assert set(get_args(Kind)) == set(COMPONENTS)
    assert not set(BOARDS) & set(REFERENCE_BOARDS)
    assert not set(COMPONENTS) & set(REFERENCE_COMPONENTS)
    for registry in (BOARDS, COMPONENTS, REFERENCE_BOARDS, REFERENCE_COMPONENTS):
        for id, profile in registry.items():
            assert id == profile["id"]
            assert profile["sources"] and all(url.startswith("https://") for url in profile["sources"])
            assert profile["support"]["planning"] is profile["supported"]
    assert {p["driver"] for p in COMPONENTS.values() if "driver" in p} == set(DRIVERS)
    counts = search_library()["counts"]
    assert counts == {"boards": 27, "supported_boards": 6, "components": 64, "supported_components": 14}


def test_search_filters_pagination_and_copies():
    first = search_library(entry_type="component", category="motion", interface="i2c", limit=2)
    assert first["total"] >= 8
    assert first["next_offset"] == 2
    second = search_library(entry_type="component", category="motion", interface="I2C", limit=2, offset=2)
    assert not {x["id"] for x in first["results"]} & {x["id"] for x in second["results"]}
    supported = search_library(entry_type="board", supported_only=True)
    assert supported["total"] == 6 and all(p["supported"] for p in supported["results"])
    assert search_library("bmp280")["results"][0]["id"] == "bmp280-3v3-i2c"
    first["results"][0]["support"]["planning"] = "changed"
    assert isinstance(component_entry(first["results"][0]["id"])["support"]["planning"], bool)
    for kwargs in ({"limit": 101}, {"offset": -1}, {"entry_type": "unknown"}):
        with pytest.raises(DesignError):
            search_library(**kwargs)


def test_reference_profiles_are_discoverable_but_cannot_plan():
    assert not board_entry("pico-w")["supported"]
    assert not component_entry("max30102")["supported"]
    with pytest.raises(DesignError) as exc:
        board_profile("pico-w")
    assert exc.value.code == "board_reference_only"
    with pytest.raises(DesignError) as exc:
        component_profile("max30102")
    assert exc.value.code == "component_reference_only"
    with pytest.raises(ValidationError):
        DesignRequest(board="pico-w", components=[{"id": "led", "kind": "led"}])


def test_nano_analog_only_pins_and_aliases():
    board = board_profile("nano-atmega328p-new-bootloader")
    assert canonical_pin(board, "SDA") == "A4"
    assert canonical_pin(board, "D14") == "A0"
    for pin in ("A6", "A7"):
        r = DesignRequest(
            board=board["id"],
            components=[
                {"id": "dial", "kind": "potentiometer", "pins": {"SIG": pin}},
            ],
        )
        assert solve(r)["assignments"]["dial.SIG"] == pin
        for kind, role in (("button", "SIG"), ("led", "A")):
            with pytest.raises(DesignError):
                solve(
                    DesignRequest(
                        board=board["id"],
                        components=[
                            {"id": "part", "kind": kind, "pins": {role: pin}},
                        ],
                    )
                )
    with pytest.raises(DesignError):
        canonical_pin(board, "D20")  # A6 does not have a digital alias.


def test_mega_fixed_bus_pwm_and_analog_aliases():
    board = board_profile("mega2560-r3")
    assert canonical_pin(board, "SDA") == "20"
    assert canonical_pin(board, "SCL") == "21"
    assert canonical_pin(board, "69") == "A15"
    assert {p["name"] for p in board["pins"] if "pwm" in p["capabilities"]} == {
        *map(str, range(2, 14)),
        "44",
        "45",
        "46",
    }
    r = DesignRequest(
        board=board["id"],
        components=[
            {"id": "one", "kind": "button"},
            {"id": "two", "kind": "potentiometer"},
        ],
    )
    assert not validate_assignment(r, {"one.SIG": "69", "two.SIG": "A15"})["ok"]
    files = render_project(DesignRequest.model_validate_json((ROOT / "examples/mega.json").read_text()))
    assert "ledc" not in files["src/main.cpp"] and "analogWrite" in files["src/main.cpp"]
    assert "board = megaatmega2560" in files["platformio.ini"]


def test_s3_memory_variants_do_not_inherit_psram_restrictions():
    n8 = board_profile("esp32-s3-devkitc-1-v1.1-n8")
    n8r8 = board_profile(S3)
    for pin in ("35", "36", "37"):
        assert not next(p for p in n8["pins"] if p["name"] == pin)["blocked"]
        assert "PSRAM" in next(p for p in n8r8["pins"] if p["name"] == pin)["blocked"]
    assert n8["psram_mb"] == 0 and not any("BOARD_HAS_PSRAM" in v for v in n8["build_options"])


def test_classic_esp32_input_only_pins_and_boot_flash_exclusions():
    board = "esp32-devkitc-v4-wroom32e-n4"
    for pin in ("34", "35", "VP", "VN"):
        analog = DesignRequest(
            board=board,
            components=[
                {"id": "dial", "kind": "potentiometer", "pins": {"SIG": pin}},
            ],
        )
        assert solve(analog)["assignments"]["dial.SIG"] in {"34", "35", "36", "39"}
        for kind, role in (("button", "SIG"), ("led", "A")):
            with pytest.raises(DesignError):
                solve(
                    DesignRequest(
                        board=board,
                        components=[
                            {"id": "part", "kind": kind, "pins": {role: pin}},
                        ],
                    )
                )
    for pin in ("0", "1", "2", "3", "5", "6", "9", "10", "11", "12", "15"):
        with pytest.raises(DesignError):
            solve(
                DesignRequest(
                    board=board,
                    preserve_jtag=False,
                    components=[
                        {"id": "part", "kind": "led", "pins": {"A": pin}},
                    ],
                )
            )
    assert canonical_pin(board_profile(board), "SDA") == "21"
    assert canonical_pin(board_profile(board), "SCL") == "22"
    with pytest.raises(DesignError):
        solve(
            DesignRequest(
                board=board,
                components=[
                    {"id": "dial", "kind": "potentiometer", "pins": {"SIG": "25"}},
                ],
            )
        )


@pytest.mark.parametrize("kind", [k for k, p in COMPONENTS.items() if "driver" in p])
def test_each_sensor_generates_consistent_bus_wiring_driver_and_dependencies(kind):
    profile = component_profile(kind)
    request = DesignRequest(board=S3, components=[{"id": "sensor", "kind": kind}])
    files = render_project(request)
    netlist, plan = json.loads(files["netlist.json"]), json.loads(files["plan.json"])
    assert plan["assignments"] == {"sensor.SDA": "8", "sensor.SCL": "9"}
    assert request.components[0].address == profile["default_address"]
    assert {p["id"] for p in netlist["parts"] if p["type"] == "resistor"} == {
        "r_bus_sda",
        "r_bus_scl",
    }
    assert f"#include <{DRIVERS[profile['driver']].header}>" in files["src/main.cpp"]
    assert DRIVERS[profile["driver"]].dependency in files["platformio.ini"]
    assert "qualified 3.3V I2C module" in files["WIRING.md"]
    with pytest.raises(DesignError) as exc:
        solve(DesignRequest(board="uno-r3", components=[{"id": "sensor", "kind": kind}]))
    assert exc.value.code == "supply_voltage_mismatch"
    with pytest.raises(ValidationError):
        DesignRequest(board=S3, components=[{"id": "sensor", "kind": kind, "address": 1}])


def test_cross_model_addresses_and_mixed_bus_consumers():
    request = DesignRequest(
        board=S3,
        components=[
            {"id": "climate", "kind": "bme280-3v3-i2c"},
            {"id": "pressure", "kind": "bmp280-3v3-i2c"},
        ],
    )
    with pytest.raises(DesignError) as exc:
        solve(request)
    assert exc.value.code == "i2c_address_conflict"
    request.components[1].address = 119
    plan = solve(request)
    assert plan["assignments"]["climate.SDA"] == plan["assignments"]["pressure.SDA"]
    mixed = DesignRequest(
        board=S3,
        components=[
            {"id": "climate", "kind": "bme280-3v3-i2c", "pins": {"SDA": "10"}},
            {"id": "screen", "kind": "ssd1306-3v3-i2c"},
        ],
    )
    files = render_project(mixed)
    assert "Wire.begin(pin_climate_SDA, pin_climate_SCL)" in files["src/main.cpp"]
    assert "Wire.begin(pin_screen" not in files["src/main.cpp"]
    assert len([p for p in json.loads(files["netlist.json"])["parts"] if p["type"] == "resistor"]) == 2


def test_nine_sensor_example_is_feasible_with_unique_addresses():
    request = DesignRequest.model_validate_json((ROOT / "examples/sensor-library.json").read_text())
    plan = solve(request)
    assert len({c.address for c in request.components}) == 9
    assert len(set(plan["assignments"].values())) == 2
    assert plan["validation"]["rail_loads_ma"]["3.3"] < 100
