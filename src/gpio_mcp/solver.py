"""Finite-domain feasibility solver: MRV + forward checking + deterministic preferences."""

from collections import defaultdict
from dataclasses import dataclass

from .catalog import board_profile, canonical_pin, component_profile
from .models import DesignError, DesignRequest


@dataclass
class Problem:
    board: dict
    variables: dict
    targets: dict
    excluded: dict
    loads: dict
    gpio_load_ma: float
    supplies: dict


def _electrical(request, board):
    loads = defaultdict(float)
    gpio_load = 0.0
    supplies = {}
    pwm_count = 0
    addresses = {}
    for c in request.components:
        profile = component_profile(c.kind)
        voltage = c.supply_v if c.supply_v is not None else board["logic_v"]
        supplies[c.id] = voltage
        if voltage != board["logic_v"]:
            raise DesignError(
                "logic_voltage_mismatch",
                "Direct wiring requires the same logic and supply domain",
                {
                    "component": c.id,
                    "supply_v": voltage,
                    "board_logic_v": board["logic_v"],
                    "remedy": "Use a separately reviewed level-shifting profile (not in MVP).",
                },
            )
        if "supply_range_v" in profile:
            low, high = profile["supply_range_v"]
            if not low <= voltage <= high:
                raise DesignError(
                    "supply_voltage_mismatch",
                    "Component profile does not accept this voltage",
                    {"component": c.id, "required_range_v": [low, high], "actual_v": voltage},
                )
        if c.kind == "led":
            current = max(0, (voltage * 1.05 - profile["vf_min_v"]) / (c.resistor_ohms * 0.95) * 1000)
            limit = min(board["gpio_limit_ma"], profile["gpio_limit_ma"])
            if current > limit:
                raise DesignError(
                    "gpio_overcurrent",
                    "LED series resistor is too small",
                    {"component": c.id, "worst_case_ma": round(current, 3), "limit_ma": limit},
                )
            gpio_load += current
            pwm_count += int(c.pwm)
        elif c.kind == "button":
            current = 0.3  # conservative internal pull-up load policy
        elif c.kind == "potentiometer":
            current = voltage * 1.05 / 9500 * 1000
        elif c.kind == "ds18b20":
            current = profile["max_current_ma"] + voltage * 1.05 / 4465 * 1000
        else:
            current = profile["max_current_ma"]
            if c.address in addresses:
                raise DesignError(
                    "i2c_address_conflict",
                    "Two devices have the same address on the single I2C bus",
                    {"address": hex(c.address), "components": [addresses[c.address], c.id]},
                )
            addresses[c.address] = c.id
        loads[str(float(voltage))] += current
    if addresses:
        loads[str(float(board["logic_v"]))] += 2 * board["logic_v"] * 1.05 / 4465 * 1000
    if pwm_count > board["pwm_channels"]:
        raise DesignError("pwm_exhausted", "PWM channel budget exceeded", {"requested": pwm_count})
    if gpio_load > board["gpio_total_policy_ma"]:
        raise DesignError(
            "gpio_aggregate_current",
            "Aggregate GPIO current exceeds conservative MVP policy",
            {"load_ma": round(gpio_load, 3), "policy_ma": board["gpio_total_policy_ma"]},
        )
    for rail, load in loads.items():
        if load > board["rails"][rail]["budget_ma"]:
            raise DesignError(
                "rail_overcurrent",
                "External load exceeds rail budget",
                {"rail_v": rail, "load_ma": round(load, 3), "budget_ma": board["rails"][rail]["budget_ma"]},
            )
    return dict(loads), gpio_load, supplies


def build_problem(request: DesignRequest) -> Problem:
    board = board_profile(request.board)
    loads, gpio_load, supplies = _electrical(request, board)
    reserved = {canonical_pin(board, p) for p in request.reserved_pins}
    variables, targets, excluded = {}, {}, {}
    fixed = {}
    for c in request.components:
        roles = component_profile(c.kind)["roles"].copy()
        if c.kind == "led" and c.pwm:
            roles["A"] = "pwm"
        unknown = set(c.pins) - set(roles)
        if unknown:
            raise DesignError(
                "unknown_signal",
                "Pin overrides contain an unknown signal",
                {"component": c.id, "signals": sorted(unknown)},
            )
        for role, cap in roles.items():
            key = f"{c.id}.{role}"
            variable = f"@i2c.{role}" if cap.startswith("i2c_") else key
            targets[key] = variable
            if role in c.pins:
                pin = canonical_pin(board, c.pins[role])
                if variable in fixed and fixed[variable] != pin:
                    raise DesignError(
                        "i2c_bus_conflict",
                        "Shared I2C signals must use the same physical pins",
                        {"signal": role, "pins": [fixed[variable], pin]},
                    )
                fixed[variable] = pin
            if variable in variables:
                continue
            candidates, rejects = [], {}
            for pin in board["pins"]:
                n = pin["name"]
                reason = pin["blocked"]
                if not reason and n in reserved:
                    reason = "reserved by user"
                if board["family"].startswith("esp32"):
                    if not reason and request.preserve_usb and n in board["native_usb_pins"]:
                        reason = "preserve native USB"
                    if not reason and request.preserve_jtag and n in board["jtag_pins"]:
                        reason = "preserve external JTAG"
                    if not reason and cap == "adc" and pin.get("adc_unit") != board["adc_unit_policy"]:
                        reason = "ADC1-only MVP policy (avoids ADC2 driver/Wi-Fi limitations)"
                if not reason and cap not in pin["capabilities"]:
                    reason = f"does not support {cap}"
                if not reason and c.kind == "button" and not pin.get("internal_pullup", True):
                    reason = "Button profile requires an internal pull-up; this input-only pin has none"
                if reason:
                    rejects[n] = reason
                else:
                    cost = pin["preference_penalty"]
                    if cap not in ("adc", "i2c_sda", "i2c_scl") and "adc" in pin["capabilities"]:
                        cost += 30  # preserve scarce analog pads
                    if cap == "digital_out" and "pwm" in pin["capabilities"]:
                        cost += 5  # preserve scarce Uno PWM pads
                    if cap in ("i2c_sda", "i2c_scl"):
                        default = board["i2c_default"][0 if cap == "i2c_sda" else 1]
                        if n != default:
                            cost += 20
                    candidates.append((cost, board["pins"].index(pin), n))
            variables[variable] = {"capability": cap, "domain": [t[2] for t in sorted(candidates)]}
            excluded[variable] = rejects
    # Apply overrides after collecting all shared-bus consumers.
    for var, pin in fixed.items():
        domain = variables[var]["domain"]
        if pin not in domain:
            raise DesignError(
                "incompatible_pin",
                "Requested pin violates a board or signal constraint",
                {"signal": var, "pin": pin, "reason": excluded[var].get(pin, "not a compatible candidate")},
            )
        variables[var]["domain"] = [pin]
        variables[var]["fixed_by_user"] = True
    return Problem(board, variables, targets, excluded, loads, gpio_load, supplies)


def validate_assignment(request: DesignRequest, assignments: dict[str, str]) -> dict:
    """Independent checking path; does not invoke search or accept a claimed valid flag."""
    problem = build_problem(request)
    errors = []
    if set(assignments) != set(problem.targets):
        errors.append({"code": "signal_set_mismatch", "expected": sorted(problem.targets)})
    owners, bus_pins = {}, {}
    for key, name in assignments.items():
        if key not in problem.targets:
            continue
        variable = problem.targets[key]
        try:
            pin = canonical_pin(problem.board, name)
        except DesignError as exc:
            errors.append({"signal": key, **exc.as_dict()})
            continue
        if pin not in problem.variables[variable]["domain"]:
            errors.append({"code": "incompatible_pin", "signal": key, "pin": pin})
        if pin in owners and owners[pin] != variable:
            errors.append({"code": "pin_conflict", "signals": [owners[pin], variable], "pin": pin})
        owners[pin] = variable
        if variable in bus_pins and bus_pins[variable] != pin:
            errors.append({"code": "i2c_bus_conflict", "signal": variable})
        bus_pins[variable] = pin
    return {
        "ok": not errors,
        "errors": errors,
        "rail_loads_ma": {k: round(v, 3) for k, v in problem.loads.items()},
        "gpio_load_ma": round(problem.gpio_load_ma, 3),
    }


def solve(request: DesignRequest, *, max_nodes: int = 50000) -> dict:
    problem = build_problem(request)
    nodes = 0

    def search(chosen, used):
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes:
            raise DesignError(
                "search_limit", "Search budget reached; feasibility is unknown", {"max_nodes": max_nodes}
            )
        if len(chosen) == len(problem.variables):
            return chosen.copy()
        remaining = {
            k: [p for p in v["domain"] if p not in used]
            for k, v in problem.variables.items()
            if k not in chosen
        }
        variable = min(remaining, key=lambda k: (len(remaining[k]), k))
        if not remaining[variable]:
            return None
        for pin in remaining[variable]:
            chosen[variable] = pin
            result = search(chosen, used | {pin})
            if result is not None:
                return result
            del chosen[variable]
        return None

    chosen = search({}, set())
    if chosen is None:
        raise DesignError(
            "unsatisfiable",
            "No conflict-free assignment exists under these constraints",
            {
                "candidate_domains": {k: v["domain"] for k, v in problem.variables.items()},
                "excluded_pins": problem.excluded,
                "nodes_visited": nodes,
                "note": "This is constraint evidence, not a minimal unsatisfiable core.",
            },
        )
    assignments = {key: chosen[var] for key, var in problem.targets.items()}
    validation = validate_assignment(request, assignments)
    if not validation["ok"]:
        raise RuntimeError("Internal error: solver returned an invalid assignment")
    return {
        "ok": True,
        "board": request.board,
        "assignments": assignments,
        "supplies_v": problem.supplies,
        "pwm_channels": {c.id: n for n, c in enumerate(c for c in request.components if c.pwm)},
        "validation": validation,
        "solver": {
            "algorithm": "MRV backtracking with forward checking",
            "nodes_visited": nodes,
            "objective": "first feasible, deterministic",
        },
        "explanations": {
            key: {
                "pin": chosen[var],
                "requires": problem.variables[var]["capability"],
                "candidates": problem.variables[var]["domain"],
                "fixed_by_user": problem.variables[var].get("fixed_by_user", False),
                "excluded_pins": problem.excluded[var],
                "reason": "Compatible exposed pin; respects reservations, unique ownership and bus sharing.",
            }
            for key, var in problem.targets.items()
        },
        "assumptions": [
            "Board powered by USB; all components share ground.",
            "Power budgets are conservative MVP policies, not a complete electrical sign-off.",
            "Review exact module, PCB revision, component profile assumptions and actual wiring.",
            *problem.board["notes"],
            *(f"{c.id}: {s}" for c in request.components for s in component_profile(c.kind)["assumptions"]),
        ],
    }
