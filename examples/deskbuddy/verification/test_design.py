"""Desk Buddy electrical contracts and delivered artifact checks, no hardware required."""

import copy
import csv
import json
import re
import unittest
from pathlib import Path

from gpio_mcp.models import DesignError, DesignRequest
from gpio_mcp.solver import validate_assignment

ROOT = Path(__file__).resolve().parents[1]
REQUEST = json.loads((ROOT / "request.json").read_text(encoding="utf-8"))
PLAN = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))


class DeskBuddyChecks(unittest.TestCase):
    def test_delivered_mapping_validates_independently(self):
        self.assertTrue(validate_assignment(DesignRequest.model_validate(REQUEST), PLAN["assignments"])["ok"])

    def test_memory_boot_usb_jtag_and_serial_pins_rejected(self):
        request = DesignRequest.model_validate(REQUEST)
        for pin in [
            "0",
            "3",
            "19",
            "20",
            "35",
            "36",
            "37",
            "38",
            "39",
            "40",
            "41",
            "42",
            "43",
            "44",
            "45",
            "46",
        ]:
            with self.subTest(pin=pin):
                mapping = {**PLAN["assignments"], "pet.SIG": pin}
                self.assertFalse(validate_assignment(request, mapping)["ok"])

    def test_button_cannot_own_a_bus_pin(self):
        result = validate_assignment(
            DesignRequest.model_validate(REQUEST), {**PLAN["assignments"], "pet.SIG": "8"}
        )
        self.assertIn("pin_conflict", [error["code"] for error in result["errors"]])

    def test_missing_signal_is_rejected(self):
        mapping = dict(PLAN["assignments"])
        mapping.pop("face.SDA")
        self.assertFalse(validate_assignment(DesignRequest.model_validate(REQUEST), mapping)["ok"])

    def test_direct_five_volt_module_is_rejected(self):
        request = copy.deepcopy(REQUEST)
        request["components"][0]["supply_v"] = 5.0
        with self.assertRaises(DesignError) as caught:
            validate_assignment(DesignRequest.model_validate(request), PLAN["assignments"])
        self.assertEqual(caught.exception.code, "logic_voltage_mismatch")

    def test_duplicate_bus_address_is_rejected(self):
        request = copy.deepcopy(REQUEST)
        request["components"].append({"id": "secondface", "kind": "ssd1306-3v3-i2c", "address": 60})
        with self.assertRaises(DesignError) as caught:
            validate_assignment(DesignRequest.model_validate(request), PLAN["assignments"])
        self.assertEqual(caught.exception.code, "i2c_address_conflict")

    def test_application_and_sketch_match_solved_pins_and_addresses(self):
        source = (ROOT / "firmware/src/main.cpp").read_text(encoding="utf-8")
        self.assertEqual(source, (ROOT / "firmware/sketch/sketch.ino").read_text(encoding="utf-8"))
        actual = {
            name: int(value, 0)
            for name, value in re.findall(r"constexpr uint8_t (\w+) = (0x[\dA-Fa-f]+|\d+);", source)
        }
        self.assertEqual(actual["SDA_PIN"], int(PLAN["assignments"]["face.SDA"]))
        self.assertEqual(actual["SCL_PIN"], int(PLAN["assignments"]["face.SCL"]))
        self.assertEqual(actual["BUTTON_PIN"], int(PLAN["assignments"]["pet.SIG"]))
        self.assertEqual(
            [actual["OLED_ADDRESS"], actual["BME_ADDRESS"], actual["LIGHT_ADDRESS"]],
            [c["address"] for c in REQUEST["components"][:3]],
        )
        for device in ["climate", "light"]:
            self.assertEqual(PLAN["assignments"][device + ".SDA"], str(actual["SDA_PIN"]))
            self.assertEqual(PLAN["assignments"][device + ".SCL"], str(actual["SCL_PIN"]))

    def test_pinned_build_configuration_matches_mcp(self):
        self.assertEqual(
            (ROOT / "firmware/platformio.ini").read_bytes(), (ROOT / "diagnostic/platformio.ini").read_bytes()
        )

    def test_netlist_has_shared_pullups_and_grounded_button(self):
        netlist = json.loads((ROOT / "netlist.json").read_text(encoding="utf-8"))
        wires = {(wire["from"], wire["to"]) for wire in netlist["connections"]}
        for resistor, pin in [("r_bus_sda", "8"), ("r_bus_scl", "9")]:
            self.assertIn(("board:3V3", resistor + ":1"), wires)
            self.assertIn((resistor + ":2", "board:" + pin), wires)
        self.assertIn(("board:21", "c_pet:1"), wires)
        self.assertIn(("c_pet:2", "board:GND"), wires)
        for device in ["face", "climate", "light"]:
            self.assertIn(("board:3V3", "c_" + device + ":VCC"), wires)
            self.assertIn(("c_" + device + ":GND", "board:GND"), wires)

    def test_ngspice_button_releases_presses_and_releases(self):
        with (ROOT / "simulation/traces.csv").open(newline="", encoding="utf-8") as stream:
            rows = [{key: float(value) for key, value in row.items()} for row in csv.DictReader(stream)]
        for time, expected in [(0.05, 3.3), (0.2, 0.0), (0.4, 3.3)]:
            with self.subTest(time=time):
                row = min(rows, key=lambda r: abs(r["time_s"] - time))
                self.assertAlmostEqual(row["pet_voltage_V"], expected, delta=0.02)
        self.assertAlmostEqual(rows[-1]["face_sda_voltage_V"], 3.3, delta=0.02)
        self.assertAlmostEqual(rows[-1]["face_scl_voltage_V"], 3.3, delta=0.02)
        self.assertAlmostEqual(rows[-1]["rail_3.3_current_A"], 0.045, delta=0.0001)


if __name__ == "__main__":
    unittest.main()
