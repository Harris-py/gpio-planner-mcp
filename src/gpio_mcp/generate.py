"""All artifacts are derived from the same validated assignment and electrical model."""

import html
import json

from .catalog import COMPONENTS, board_profile
from .drivers import DRIVERS, substitute
from .models import DesignRequest
from .solver import solve


def json_text(value):
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def wiring_netlist(request, plan):
    """Native wiring format: physical part terminals and explicit point-to-point wires."""
    board = board_profile(request.board)
    board_pins = [p["name"] for p in board["pins"]]
    board_pins += [rail["pin"] for rail in board["rails"].values()] + [board["ground"]]
    parts = [
        {
            "type": "board",
            "id": "board",
            "profile": request.board,
            "label": board["name"],
            "pins": board_pins,
            "properties": {},
        }
    ]
    connections = []
    ground = f"board:{board['ground']}"

    def wire(a, b, color="green"):
        connections.append({"from": a, "to": b, "color": color})

    def resistor(rid, ohms):
        parts.append(
            {
                "type": "resistor",
                "id": rid,
                "label": f"{ohms} ohm",
                "pins": ["1", "2"],
                "properties": {"resistance_ohms": ohms},
            }
        )

    terminals = {
        "led": ["ANODE", "CATHODE"],
        "button": ["1", "2"],
        "potentiometer": ["HIGH", "LOW", "WIPER"],
        "ds18b20": ["VDD", "GND", "DQ"],
        "ssd1306-3v3-i2c": ["VCC", "GND", "SDA", "SCL"],
    }
    terminals.update(
        {kind: ["VCC", "GND", "SDA", "SCL"] for kind, profile in COMPONENTS.items() if "driver" in profile}
    )
    for c in request.components:
        pid = f"c_{c.id}"
        properties = {"address": c.address} if "SDA" in COMPONENTS[c.kind]["roles"] else {}
        if c.kind == "potentiometer":
            properties["resistance_ohms"] = 10000
        parts.append(
            {"type": c.kind, "id": pid, "label": c.id, "pins": terminals[c.kind], "properties": properties}
        )
        pins = {
            role.split(".")[1]: pin for role, pin in plan["assignments"].items() if role.split(".")[0] == c.id
        }
        supply = f"board:{board['rails'][str(float(plan['supplies_v'][c.id]))]['pin']}"
        if c.kind == "led":
            rid = f"r_{c.id}"
            resistor(rid, c.resistor_ohms)
            wire(f"board:{pins['A']}", f"{rid}:1")
            wire(f"{rid}:2", f"{pid}:ANODE")
            wire(f"{pid}:CATHODE", ground, "black")
        elif c.kind == "button":
            wire(f"board:{pins['SIG']}", f"{pid}:1")
            wire(f"{pid}:2", ground, "black")
        elif c.kind == "potentiometer":
            wire(supply, f"{pid}:HIGH", "red")
            wire(f"{pid}:LOW", ground, "black")
            wire(f"board:{pins['SIG']}", f"{pid}:WIPER")
        else:
            supply_terminal = "VDD" if c.kind == "ds18b20" else "VCC"
            wire(supply, f"{pid}:{supply_terminal}", "red")
            wire(f"{pid}:GND", ground, "black")
            for role, pin in pins.items():
                wire(f"board:{pin}", f"{pid}:{role}")
            if c.kind == "ds18b20":
                rid = f"r_{c.id}"
                resistor(rid, 4700)
                wire(supply, f"{rid}:1", "red")
                wire(f"{rid}:2", f"{pid}:DQ")
    bus_devices = [c for c in request.components if "SDA" in COMPONENTS[c.kind]["roles"]]
    if bus_devices:
        for role in ("SDA", "SCL"):
            rid = f"r_bus_{role.lower()}"
            resistor(rid, 4700)
            wire(f"board:{board['rails'][str(float(board['logic_v']))]['pin']}", f"{rid}:1", "red")
            wire(f"{rid}:2", f"board:{plan['assignments'][bus_devices[0].id + '.' + role]}")
    return {
        "schema_version": 1,
        "format": "gpio-planner-wiring",
        "board": request.board,
        "parts": parts,
        "connections": connections,
    }


def firmware(request, plan):
    is_esp32 = board_profile(request.board)["family"].startswith("esp32")
    ds = [c for c in request.components if c.kind == "ds18b20"]
    oleds = [c for c in request.components if c.kind == "ssd1306-3v3-i2c"]
    sensors = [c for c in request.components if "driver" in COMPONENTS[c.kind]]
    bus_devices = [c for c in request.components if "SDA" in COMPONENTS[c.kind]["roles"]]
    lines = [
        "// Generated from a validated GPIO plan. Review WIRING.md before connecting hardware.",
        "#include <Arduino.h>",
    ]
    if ds:
        lines += ["#include <OneWire.h>", "#include <DallasTemperature.h>"]
    if oleds:
        lines += ["#include <Wire.h>", "#include <Adafruit_GFX.h>", "#include <Adafruit_SSD1306.h>"]
    if sensors:
        lines += ["#include <Wire.h>"]
        lines += [
            f"#include <{header}>"
            for header in sorted({DRIVERS[COMPONENTS[c.kind]["driver"]].header for c in sensors})
        ]
    for key, pin in plan["assignments"].items():
        lines.append(f"constexpr uint8_t pin_{key.replace('.', '_')} = {pin};")
    for c in ds:
        lines += [f"OneWire ow_{c.id}(pin_{c.id}_DQ);", f"DallasTemperature sensor_{c.id}(&ow_{c.id});"]
    for c in oleds:
        lines.append(f"Adafruit_SSD1306 display_{c.id}(128, 64, &Wire, -1);")
    for c in sensors:
        driver = DRIVERS[COMPONENTS[c.kind]["driver"]]
        lines.append(f"{driver.cpp_type} sensor_{c.id};")
    lines += ["", "void setup() {", "  Serial.begin(115200);"]
    if bus_devices:
        c = bus_devices[0]
        lines.append(f"  Wire.begin(pin_{c.id}_SDA, pin_{c.id}_SCL);" if is_esp32 else "  Wire.begin();")
    for c in request.components:
        if c.kind == "led":
            if c.pwm and is_esp32:
                channel = plan["pwm_channels"][c.id]
                lines += [
                    f"  ledcSetup({channel}, 5000, 8);",
                    f"  ledcAttachPin(pin_{c.id}_A, {channel});",
                    f"  ledcWrite({channel}, 0);",
                ]
            else:
                lines += [f"  pinMode(pin_{c.id}_A, OUTPUT);", f"  digitalWrite(pin_{c.id}_A, LOW);"]
        elif c.kind == "button":
            lines.append(f"  pinMode(pin_{c.id}_SIG, INPUT_PULLUP);")
        elif c.kind == "potentiometer":
            lines.append(f"  pinMode(pin_{c.id}_SIG, INPUT);")
        elif c.kind == "ds18b20":
            lines.append(f"  sensor_{c.id}.begin();")
        elif c in sensors:
            driver = DRIVERS[COMPONENTS[c.kind]["driver"]]
            lines += [
                f"  if (!{substitute(driver.begin, c)}) {{",
                f'    Serial.println("Sensor init failed: {c.id}");',
                "    while (true) { delay(1000); }",
                "  }",
            ]
            if COMPONENTS[c.kind]["driver"] == "sht40":
                lines.append(f"  sensor_{c.id}.setHeater(SHT4X_NO_HEATER);")
        else:
            lines += [
                f"  if (!display_{c.id}.begin(SSD1306_SWITCHCAPVCC, {hex(c.address)}, true, false)) {{",
                f'    Serial.println("OLED init failed: {c.id}");',
                "    while (true) { delay(1000); }",
                "  }",
                f"  display_{c.id}.clearDisplay();",
                f"  display_{c.id}.setTextSize(1);",
                f"  display_{c.id}.setTextColor(SSD1306_WHITE);",
                f"  display_{c.id}.setCursor(0, 0);",
                f'  display_{c.id}.println("GPIO Planner ready");',
                f"  display_{c.id}.display();",
            ]
    lines += [
        '  Serial.println("GPIO_MCP_READY");',
        "}",
        "",
        "void loop() {",
        "  const bool phase = (millis() / 500) % 2;",
        "  (void)phase;",
    ]
    for c in request.components:
        if c.kind == "led":
            if c.pwm:
                lines.append(
                    f"  ledcWrite({plan['pwm_channels'][c.id]}, phase ? 128 : 0);"
                    if is_esp32
                    else f"  analogWrite(pin_{c.id}_A, phase ? 128 : 0);"
                )
            else:
                lines.append(f"  digitalWrite(pin_{c.id}_A, phase ? HIGH : LOW);")
    lines += [
        "  static unsigned long lastSample = 0;",
        "  if (millis() - lastSample >= 500) {",
        "    lastSample = millis();",
    ]
    for c in request.components:
        if c.kind in ("button", "potentiometer"):
            fn = "digitalRead" if c.kind == "button" else "analogRead"
            lines += [f'    Serial.print("{c.id}=");', f"    Serial.println({fn}(pin_{c.id}_SIG));"]
        elif c.kind == "ds18b20":
            lines += [
                f"    sensor_{c.id}.requestTemperatures();",
                f'    Serial.print("{c.id}_C=");',
                f"    Serial.println(sensor_{c.id}.getTempCByIndex(0));",
            ]
        elif c in sensors:
            driver = DRIVERS[COMPONENTS[c.kind]["driver"]]
            lines += ["    " + substitute(template, c) for template in driver.prepare]
            for label, expression in driver.readings:
                lines += [
                    f'    Serial.print("{c.id}_{label}=");',
                    f"    Serial.println({substitute(expression, c)});",
                ]
    lines += ["  }", "  delay(10);", "}", ""]
    return "\n".join(lines)


def platformio_config(request):
    board = board_profile(request.board)
    lines = [
        "[env:target]",
        f"platform = {board['platform']}",
        f"board = {board['pio_board']}",
        "framework = arduino",
        "monitor_speed = 115200",
        *board["build_options"],
    ]
    libs = []
    if any(c.kind == "ds18b20" for c in request.components):
        libs += ["paulstoffregen/OneWire@2.3.8", "milesburton/DallasTemperature@3.11.0"]
    if any(c.kind == "ssd1306-3v3-i2c" for c in request.components):
        libs += [
            "adafruit/Adafruit SSD1306@2.5.13",
            "adafruit/Adafruit GFX Library@1.11.11",
            "adafruit/Adafruit BusIO@1.16.2",
        ]
    sensors = [c for c in request.components if "driver" in COMPONENTS[c.kind]]
    for c in sensors:
        driver = DRIVERS[COMPONENTS[c.kind]["driver"]]
        libs.append(driver.dependency)
        if driver.needs_unified_sensor:
            libs.append("adafruit/Adafruit Unified Sensor@1.1.15")
    if sensors:
        libs.append("adafruit/Adafruit BusIO@1.16.2")
    libs = list(dict.fromkeys(libs))
    if libs:
        lines += ["lib_deps =", *("  " + dep for dep in libs)]
    return "\n".join(lines) + "\n"


def wiring_svg(request, data):
    # A terminal-to-terminal wiring diagram, including resistors and supply connections.
    rows = data["connections"]
    height = 140 + len(rows) * 38
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" '
        f'height="{height}" viewBox="0 0 1000 {height}">',
        '<rect width="100%" height="100%" fill="#f4f7fb"/>',
        '<g font-family="Segoe UI,Arial,sans-serif" fill="#17283e">',
        '<text x="35" y="40" font-size="24" font-weight="bold">GPIO Planner Â· Wiring connections</text>',
        f'<text x="35" y="68" font-size="14">{html.escape(request.board)}</text>',
        '<text x="35" y="92" font-size="12">Each row is one physical wire. '
        "Review WIRING.md and component assumptions.</text>",
    ]
    for i, connection in enumerate(rows):
        source, target, color = connection["from"], connection["to"], connection["color"]
        y = 130 + i * 38
        stroke = {"red": "#d53a42", "black": "#293444"}.get(color, "#228765")
        svg += [
            f'<rect x="30" y="{y - 20}" width="940" height="32" rx="6" fill="white"/>',
            f'<text x="45" y="{y}" font-size="14">{html.escape(source)}</text>',
            f'<path d="M330 {y - 5}H660" stroke="{stroke}" stroke-width="3"/>',
            f'<circle cx="330" cy="{y - 5}" r="4" fill="{stroke}"/>',
            f'<circle cx="660" cy="{y - 5}" r="4" fill="{stroke}"/>',
            f'<text x="680" y="{y}" font-size="14">{html.escape(target)}</text>',
        ]
    return "\n".join(svg + ["</g></svg>\n"])


def render_project(request: DesignRequest) -> dict[str, str]:
    plan = solve(request)
    data = wiring_netlist(request, plan)
    board = board_profile(request.board)
    code = firmware(request, plan)
    md = [
        f"# Wiring review: {board['name']}",
        "",
        "Generated firmware is a component exercise scaffold:",
        "LEDs blink/dim, inputs print, DS18B20 temperatures print, and OLEDs show a ready message.",
        "Power the board through USB. Disconnect power while assembling. Common ground is required.",
        "",
        "| Signal | Physical board pin |",
        "| --- | --- |",
    ]
    md += [f"| {k} | {v} |" for k, v in plan["assignments"].items()]
    md += ["", "## Parts and assembly"]
    for c in request.components:
        if c.kind == "led":
            md += [f"- {c.id}: red LED, {c.resistor_ohms} ohm series resistor; cathode to ground."]
        elif c.kind == "button":
            md += [f"- {c.id}: normally open button between assigned pin and ground; internal pull-up."]
        elif c.kind == "potentiometer":
            md += [f"- {c.id}: 10k potentiometer endpoints to {board['logic_v']}V and ground; wiper to SIG."]
        elif c.kind == "ds18b20":
            md += [
                f"- {c.id}: DS18B20 VDD to {board['logic_v']}V, ground, DQ signal; 4.7k pull-up DQ to VDD."
            ]
        elif "driver" in COMPONENTS[c.kind]:
            md += [
                f"- {c.id}: {COMPONENTS[c.kind]['name']}; address {hex(c.address)}. "
                "VCC to 3.3V, common ground, SDA/SCL to the shared bus."
            ]
        else:
            md += [f"- {c.id}: qualified 3.3V 128x64 SSD1306 module; address {hex(c.address)}."]
    if any("SDA" in COMPONENTS[c.kind]["roles"] for c in request.components):
        md += [
            "- I2C: one 4.7k pull-up from SDA to 3.3V and one from SCL to 3.3V for the shared bus.",
            "  This profile assumes no onboard pull-ups. "
            "Do not add parallel resistors without reviewing the bus.",
        ]
    md += [
        "",
        "## Checks and assumptions",
        *["- " + s for s in plan["assumptions"]],
        "",
        "Calculated load: `" + json.dumps(plan["validation"]) + "`",
        "",
        "## Build and inspect",
        "```sh",
        "pio run -e target",
        "```",
        "",
        "Open wiring.svg in a browser or image viewer; netlist.json lists every physical wire.",
        "Compile and electrical checks run locally. "
        "Optional ngspice simulation models voltages and currents.",
        "Run gpio-plan simulate PROJECT_ID with the [simulation] extra and local ngspice console installed.",
        "Electrical scenarios do not execute firmware or emulate sensor/display protocols.",
        "Use the project CLI for a tracked compile and approval-gated flash.",
        "",
        "## Arduino IDE",
        "Open sketch/sketch.ino. Install the matching board core and libraries from",
        "platformio.ini (remove registry owner prefixes when searching Arduino Library Manager).",
        f"Board FQBN hint: `{board['fqbn']}`.",
        "ESP32 firmware targets Arduino-ESP32 2.0.17 (the pinned PlatformIO platform); "
        "core 3.x PWM APIs differ.",
        "The sketch path is an alternate entry point; PlatformIO builds only src/main.cpp.",
        "",
    ]
    return {
        "request.json": json_text(request.model_dump()),
        "plan.json": json_text(plan),
        "netlist.json": json_text(data),
        "wiring.svg": wiring_svg(request, data),
        "WIRING.md": "\n".join(md),
        "src/main.cpp": code,
        "sketch/sketch.ino": code,
        "platformio.ini": platformio_config(request),
    }
