import itertools

import pytest
from pydantic import ValidationError

from gpio_mcp.catalog import board_profile, canonical_pin
from gpio_mcp.models import DesignError, DesignRequest
from gpio_mcp.solver import build_problem, solve, validate_assignment

S3 = "esp32-s3-devkitc-1-v1.1-n8r8"


def request(components, board="uno-r3", **options):
    return DesignRequest(board=board, components=components, **options)


def test_uno_pwm_and_analog_are_real_capabilities():
    r = request([{"id": "lamp", "kind": "led", "pwm": True}, {"id": "dial", "kind": "potentiometer"}])
    plan = solve(r)
    assert plan["assignments"]["lamp.A"] in {"3", "5", "6", "9", "10", "11"}
    assert plan["assignments"]["dial.SIG"].startswith("A")
    assert validate_assignment(r, plan["assignments"])["ok"]


def test_aliases_cannot_hide_physical_conflicts():
    r = request(
        [
            {"id": "a", "kind": "button", "pins": {"SIG": "A4"}},
            {"id": "b", "kind": "button", "pins": {"SIG": "D18"}},
        ]
    )
    with pytest.raises(DesignError, match="No conflict-free"):
        solve(r)
    assert canonical_pin(board_profile("uno-r3"), "SDA") == "A4"
    assert not validate_assignment(
        request([{"id": "a", "kind": "button"}, {"id": "b", "kind": "button"}]),
        {"a.SIG": "18", "b.SIG": "A4"},
    )["ok"]


@pytest.mark.parametrize("pin", ["0", "3", "35", "36", "37", "38", "43", "44", "45", "46"])
def test_exact_n8r8_revision_reservations(pin):
    with pytest.raises(DesignError) as exc:
        solve(
            request(
                [{"id": "lamp", "kind": "led", "pins": {"A": pin}}],
                S3,
                preserve_usb=False,
                preserve_jtag=False,
            )
        )
    assert exc.value.code == "incompatible_pin"


@pytest.mark.parametrize("pin", ["22", "26", "33", "34", "49", "A0"])
def test_s3_non_exposed_or_ambiguous_pins_rejected(pin):
    with pytest.raises(DesignError) as exc:
        solve(request([{"id": "switch", "kind": "button", "pins": {"SIG": pin}}], S3))
    assert exc.value.code == "unknown_pin"


@pytest.mark.parametrize(
    "pin,option",
    [("19", "preserve_usb"), ("20", "preserve_usb"), ("39", "preserve_jtag"), ("42", "preserve_jtag")],
)
def test_optional_peripheral_reservations(pin, option):
    c = [{"id": "switch", "kind": "button", "pins": {"SIG": pin}}]
    with pytest.raises(DesignError):
        solve(request(c, S3))
    assert solve(request(c, S3, **{option: False}))["assignments"]["switch.SIG"] == pin


def test_adc2_policy_and_user_reservation():
    with pytest.raises(DesignError) as exc:
        solve(request([{"id": "dial", "kind": "potentiometer", "pins": {"SIG": "11"}}], S3))
    assert "ADC1" in exc.value.details["reason"]
    r = request([{"id": "dial", "kind": "potentiometer"}], reserved_pins=["A0", "A1"])
    assert solve(r)["assignments"]["dial.SIG"] not in {"A0", "A1"}


def test_i2c_bus_shared_at_distinct_addresses():
    r = request(
        [
            {"id": "a", "kind": "ssd1306-3v3-i2c", "address": 60},
            {"id": "b", "kind": "ssd1306-3v3-i2c", "address": 61},
        ],
        S3,
    )
    a = solve(r)["assignments"]
    assert a["a.SDA"] == a["b.SDA"] == "8"
    assert a["a.SCL"] == a["b.SCL"] == "9"
    assert validate_assignment(r, a)["ok"]
    a["b.SCL"] = "10"
    assert not validate_assignment(r, a)["ok"]


def test_i2c_address_and_bus_override_conflicts():
    with pytest.raises(DesignError) as exc:
        solve(request([{"id": "a", "kind": "ssd1306-3v3-i2c"}, {"id": "b", "kind": "ssd1306-3v3-i2c"}], S3))
    assert exc.value.code == "i2c_address_conflict"
    with pytest.raises(DesignError) as exc:
        solve(
            request(
                [
                    {"id": "a", "kind": "ssd1306-3v3-i2c", "pins": {"SDA": "8"}},
                    {"id": "b", "kind": "ssd1306-3v3-i2c", "address": 61, "pins": {"SDA": "10"}},
                ],
                S3,
            )
        )
    assert exc.value.code == "i2c_bus_conflict"


def test_i2c_overrides_share_a_single_physical_pin():
    r = request(
        [
            {"id": "a", "kind": "ssd1306-3v3-i2c"},
            {"id": "b", "kind": "ssd1306-3v3-i2c", "address": 61, "pins": {"SDA": "GPIO10"}},
        ],
        S3,
    )
    a = solve(r)["assignments"]
    assert a["a.SDA"] == a["b.SDA"] == "10"


def test_voltage_and_current_fail_closed():
    cases = [
        ([{"id": "oled", "kind": "ssd1306-3v3-i2c"}], "supply_voltage_mismatch"),
        ([{"id": "temp", "kind": "ds18b20", "supply_v": 3.3}], "logic_voltage_mismatch"),
        ([{"id": "led", "kind": "led", "resistor_ohms": 100}], "gpio_overcurrent"),
        ([{"id": f"l{i}", "kind": "led"} for i in range(6)], "gpio_aggregate_current"),
    ]
    for components, code in cases:
        with pytest.raises(DesignError) as exc:
            solve(request(components))
        assert exc.value.code == code


def test_rail_budget_and_pwm_channels():
    components = [
        {"id": "a", "kind": "ssd1306-3v3-i2c"},
        {"id": "b", "kind": "ssd1306-3v3-i2c", "address": 61},
    ]
    components += [{"id": f"l{i}", "kind": "led", "resistor_ohms": 750} for i in range(8)]
    components += [{"id": f"t{i}", "kind": "ds18b20"} for i in range(8)]
    with pytest.raises(DesignError) as exc:
        solve(request(components, S3))
    assert exc.value.code == "rail_overcurrent"
    with pytest.raises(DesignError) as exc:
        solve(
            request(
                [{"id": f"l{i}", "kind": "led", "resistor_ohms": 10000, "pwm": True} for i in range(9)], S3
            )
        )
    assert exc.value.code == "pwm_exhausted"


@pytest.mark.parametrize(
    "components",
    [
        [{"id": "a", "kind": "button"}, {"id": "a", "kind": "button"}],
        [{"id": "../inject", "kind": "led"}],
        [{"id": "a", "kind": "motor"}],
        [{"id": "a", "kind": "button", "pwm": True}],
    ],
)
def test_invalid_component_contracts(components):
    with pytest.raises(ValidationError):
        request(components)


def test_unknown_signal_and_incompatible_pwm_override():
    with pytest.raises(DesignError) as exc:
        solve(request([{"id": "l", "kind": "led", "pins": {"MISO": "4"}}]))
    assert exc.value.code == "unknown_signal"
    with pytest.raises(DesignError) as exc:
        solve(request([{"id": "l", "kind": "led", "pwm": True, "pins": {"A": "4"}}]))
    assert exc.value.code == "incompatible_pin"


def test_search_budget_is_not_reported_as_unsatisfiable():
    with pytest.raises(DesignError) as exc:
        solve(request([{"id": "a", "kind": "button"}]), max_nodes=1)
    assert exc.value.code == "search_limit"


def test_small_domains_agree_with_exhaustive_independent_oracle():
    # Independent brute-force oracle over mixed analog/digital needs and user reservations.
    for free in [("2", "3", "A0"), ("2", "A0"), ("A0", "A1"), ("2", "3")]:
        all_pins = [p["name"] for p in board_profile("uno-r3")["pins"]]
        r = request(
            [{"id": "a", "kind": "button"}, {"id": "b", "kind": "potentiometer"}],
            reserved_pins=[p for p in all_pins if p not in free],
        )
        oracle = any(a != b and b.startswith("A") for a, b in itertools.product(free, repeat=2))
        try:
            solved = solve(r)
            assert oracle
            assert validate_assignment(r, solved["assignments"])["ok"]
        except DesignError as exc:
            assert exc.code == "unsatisfiable"
            assert not oracle
        assert build_problem(r).board["id"] == "uno-r3"


def test_validation_rejects_missing_extra_and_reserved_signals():
    r = request([{"id": "a", "kind": "button"}])
    for assignments in [{}, {"a.SIG": "0"}, {"a.SIG": "2", "other.SIG": "3"}]:
        assert not validate_assignment(r, assignments)["ok"]
