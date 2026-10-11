"""Curated profiles. Limits marked policy are deliberately conservative, not chip maxima."""

import json
from copy import deepcopy
from importlib.resources import files

from .models import DesignError

UNO_SOURCE = "https://content.arduino.cc/assets/Pinout-UNOrev3_latest.pdf"
S3_SOURCE = (
    "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/"
    "esp32-s3-devkitc-1/user_guide_v1.1.html"
)
S3_GPIO_SOURCE = (
    "https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html"
)


def _uno():
    pins = []
    for n in range(20):
        name = str(n) if n < 14 else f"A{n - 14}"
        caps = ["digital_in", "digital_out", "onewire"]
        if n in (2, 3):
            caps.append("interrupt")
        special = {0: "uart_rx", 1: "uart_tx", 10: "spi_cs", 11: "spi_copi", 12: "spi_cipo", 13: "spi_sck"}
        if n in special:
            caps.append(special[n])
        if n in (3, 5, 6, 9, 10, 11):
            caps.append("pwm")
        if n >= 14:
            caps.append("adc")
        if n == 18:
            caps.append("i2c_sda")
        if n == 19:
            caps.append("i2c_scl")
        pins.append(
            {
                "name": name,
                "aliases": [f"D{n}", str(n)],
                "capabilities": caps,
                "blocked": "USB UART/programming and serial monitor" if n in (0, 1) else None,
                "preference_penalty": 2 if n == 13 else 0,
            }
        )
    return {
        "id": "uno-r3",
        "name": "Arduino Uno R3 / ATmega328P",
        "logic_v": 5.0,
        "pins": pins,
        "sources": [UNO_SOURCE],
        "verified_on": "2026-10-11",
        "rails": {
            "5.0": {"pin": "5V", "budget_ma": 100, "basis": "MVP policy under USB power"},
            "3.3": {"pin": "3.3V", "budget_ma": 50, "basis": "Arduino documented limit"},
        },
        "gpio_limit_ma": 20,
        "gpio_total_policy_ma": 40,
        "pwm_channels": 6,
        "ground": "GND",
        "platform": "atmelavr@5.1.0",
        "pio_board": "uno",
        "firmware_suffix": "hex",
        "fqbn": "arduino:avr:uno",
        "build_options": [],
        "notes": [
            "D14-D19 and A0-A5 name the same physical pads; SDA/SCL duplicate A4/A5.",
            "D0/D1 stay reserved; D13 has the onboard LED load.",
        ],
    }


def _s3():
    pins = []
    for n in [*range(22), *range(35, 49)]:
        caps = ["digital_in", "digital_out", "onewire", "pwm", "i2c_sda", "i2c_scl"]
        caps += ["interrupt", "uart_rx", "uart_tx", "spi_cs", "spi_copi", "spi_cipo", "spi_sck"]
        if 1 <= n <= 20:
            caps.append("adc")
        if n == 46:
            caps = ["digital_in", "interrupt", "uart_rx", "spi_cipo"]
        reason = None
        if n in (0, 3, 45, 46):
            reason = "boot strapping pin (MVP conservative exclusion)"
        elif n in (35, 36, 37):
            reason = "N8R8 octal PSRAM internal bus"
        elif n == 38:
            reason = "v1.1 onboard RGB LED"
        elif n in (43, 44):
            reason = "USB UART/programming and serial monitor"
        aliases = [f"GPIO{n}"] + (["TX"] if n == 43 else ["RX"] if n == 44 else [])
        pins.append(
            {
                "name": str(n),
                "aliases": aliases,
                "capabilities": caps,
                "blocked": reason,
                "adc_unit": 1 if n <= 10 else 2 if n <= 20 else None,
                "preference_penalty": 0 if n >= 21 else 1,
            }
        )
    return {
        "id": "esp32-s3-devkitc-1-v1.1-n8r8",
        "name": "Espressif ESP32-S3-DevKitC-1 v1.1 / ESP32-S3-WROOM-1-N8R8",
        "module": "ESP32-S3-WROOM-1-N8R8",
        "pcb_revision": "1.1",
        "flash_mb": 8,
        "psram_mb": 8,
        "logic_v": 3.3,
        "pins": pins,
        "sources": [S3_SOURCE, S3_GPIO_SOURCE],
        "verified_on": "2026-10-11",
        "rails": {
            "3.3": {
                "pin": "3V3",
                "budget_ma": 100,
                "basis": "MVP policy; assumes USB power and regulator headroom",
            },
            "5.0": {"pin": "5V", "budget_ma": 100, "basis": "MVP policy under USB power"},
        },
        "gpio_limit_ma": 10,
        "gpio_total_policy_ma": 40,
        "pwm_channels": 8,
        "ground": "GND",
        "platform": "espressif32@6.12.0",
        "pio_board": "esp32-s3-devkitc-1",
        "firmware_suffix": "bin",
        "fqbn": "esp32:esp32:esp32s3:FlashSize=8M,PSRAM=opi,USBMode=hwcdc,CDCOnBoot=default",
        "build_options": [
            "board_build.arduino.memory_type = qio_opi",
            "board_build.psram_type = opi",
            "board_upload.flash_size = 8MB",
            "board_build.partitions = default_8MB.csv",
            "build_flags = -DBOARD_HAS_PSRAM -DARDUINO_USB_CDC_ON_BOOT=0",
        ],
        "notes": [
            "This profile is not interchangeable with v1.0, N8 without PSRAM, or WROOM-2.",
            "GPIO22-34 are absent from these headers. ADC allocation is restricted to ADC1.",
            "USB19/20 and JTAG39-42 are reserved by default; strapping/memory pins never override.",
            "PlatformIO base board is N8: explicit qio_opi overrides configure N8R8.",
        ],
    }


def _nano():
    board = _uno()
    board.update(
        {
            "id": "nano-atmega328p-new-bootloader",
            "name": "Arduino classic Nano / ATmega328P / 5V 16MHz / new bootloader",
            "pio_board": "nanoatmega328new",
            "fqbn": "arduino:avr:nano:cpu=atmega328",
            "sources": [
                "https://docs.arduino.cc/resources/pinouts/A000005-full-pinout.pdf",
                "https://docs.platformio.org/en/latest/boards/atmelavr/nanoatmega328new.html",
            ],
            "notes": [
                "A6/A7 are analog-only; they have no digital or PWM capabilities.",
                "Select the old-bootloader reference separately; this build targets the new bootloader.",
                "D0/D1 reserved for USB UART; D13 has the onboard LED.",
            ],
        }
    )
    for n in (6, 7):
        board["pins"].append(
            {
                "name": f"A{n}",
                "aliases": [],
                "capabilities": ["adc"],
                "blocked": None,
                "preference_penalty": 0,
            }
        )
    return board


def _mega():
    board = _uno()
    pins = []
    for n in range(70):
        name = str(n) if n < 54 else f"A{n - 54}"
        caps = ["digital_in", "digital_out", "onewire"]
        if n in (*range(2, 14), 44, 45, 46):
            caps.append("pwm")
        if n in (2, 3, 18, 19, 20, 21):
            caps.append("interrupt")
        if n >= 54:
            caps.append("adc")
        special = {
            0: "uart_rx",
            1: "uart_tx",
            14: "uart_tx",
            15: "uart_rx",
            16: "uart_tx",
            17: "uart_rx",
            18: "uart_tx",
            19: "uart_rx",
            20: "i2c_sda",
            21: "i2c_scl",
            50: "spi_cipo",
            51: "spi_copi",
            52: "spi_sck",
            53: "spi_cs",
        }
        if n in special:
            caps.append(special[n])
        pins.append(
            {
                "name": name,
                "aliases": [f"D{n}", str(n)],
                "capabilities": caps,
                "blocked": "USB UART/programming and serial monitor" if n in (0, 1) else None,
                "preference_penalty": 2 if n == 13 else 0,
            }
        )
    board.update(
        {
            "id": "mega2560-r3",
            "name": "Arduino Mega 2560 Rev3 / ATmega2560",
            "pins": pins,
            "pio_board": "megaatmega2560",
            "fqbn": "arduino:avr:mega:cpu=atmega2560",
            "pwm_channels": 15,
            "sources": ["https://docs.arduino.cc/resources/pinouts/A000067-full-pinout.pdf"],
            "notes": [
                "SDA/SCL are D20/D21; A0-A15 also name D54-D69.",
                "D0/D1 stay reserved for programming; the other UART pins remain available.",
                "40mA aggregate external GPIO current is a conservative policy, not MCU port-group sign-off.",
            ],
        }
    )
    return board


def _s3_n8():
    board = _s3()
    board.update(
        {
            "id": "esp32-s3-devkitc-1-v1.1-n8",
            "name": "Espressif ESP32-S3-DevKitC-1 v1.1 / ESP32-S3-WROOM-1-N8",
            "module": "ESP32-S3-WROOM-1-N8",
            "psram_mb": 0,
            "fqbn": "esp32:esp32:esp32s3:FlashSize=8M,PSRAM=disabled,CDCOnBoot=default",
            "build_options": [
                "board_upload.flash_size = 8MB",
                "board_build.partitions = default_8MB.csv",
                "build_flags = -DARDUINO_USB_CDC_ON_BOOT=0",
            ],
            "notes": [
                "Exact v1.1 N8 module with no PSRAM; GPIO35-37 do not use an octal PSRAM bus.",
                "GPIO38 onboard RGB LED stays excluded; USB/JTAG reservations apply.",
            ],
        }
    )
    for pin in board["pins"]:
        if pin["name"] in {"35", "36", "37"}:
            pin["blocked"] = None
    return board


def _esp32_classic():
    board = _s3_n8()
    pins = []
    for n in [*range(20), 21, 22, 23, 25, 26, 27, 32, 33, 34, 35, 36, 39]:
        input_only = n >= 34
        caps = ["digital_in", "interrupt", "uart_rx", "spi_cipo"]
        if not input_only:
            caps += [
                "digital_out",
                "onewire",
                "pwm",
                "i2c_sda",
                "i2c_scl",
                "uart_tx",
                "spi_cs",
                "spi_copi",
                "spi_sck",
            ]
        adc_unit = 1 if n >= 32 else 2 if n in {0, 2, 4, 12, 13, 14, 15, 25, 26, 27} else None
        if adc_unit:
            caps.append("adc")
        blocked = (
            "SPI flash bus"
            if 6 <= n <= 11
            else "boot strapping pin (conservative exclusion)"
            if n in {0, 2, 5, 12, 15}
            else "USB UART/programming and serial monitor"
            if n in {1, 3}
            else None
        )
        aliases = [f"GPIO{n}", f"IO{n}"]
        aliases += {1: ["TX"], 3: ["RX"], 36: ["VP", "SVP"], 39: ["VN", "SVN"]}.get(n, [])
        pins.append(
            {
                "name": str(n),
                "aliases": aliases,
                "capabilities": caps,
                "blocked": blocked,
                "adc_unit": adc_unit,
                "internal_pullup": not input_only,
                "preference_penalty": 0,
            }
        )
    board.update(
        {
            "id": "esp32-devkitc-v4-wroom32e-n4",
            "name": "Espressif ESP32-DevKitC V4 / ESP32-WROOM-32E-N4",
            "module": "ESP32-WROOM-32E-N4",
            "pcb_revision": "V4",
            "pins": pins,
            "flash_mb": 4,
            "psram_mb": 0,
            "pwm_channels": 16,
            "pio_board": "esp32dev",
            "fqbn": "esp32:esp32:esp32:FlashSize=4M,PSRAM=disabled",
            "build_options": ["board_upload.flash_size = 4MB", "board_build.partitions = default.csv"],
            "sources": [
                "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/"
                "esp32-devkitc/user_guide.html",
                "https://docs.espressif.com/projects/esp-idf/en/stable/esp32/"
                "api-reference/peripherals/gpio.html",
            ],
            "notes": [
                "Exact WROOM-32E-N4 4MB variant; WROVER memory reservations differ.",
                "GPIO34-39 are input-only and have no internal pull-ups; 37/38 are not exposed.",
                "ADC1-only allocation; flash, boot strapping and programming pins stay excluded.",
                "Default I2C 21/22; external JTAG 12-15 is reserved by default.",
            ],
        }
    )
    return board


BOARDS = {b["id"]: b for b in (_uno(), _nano(), _mega(), _s3(), _s3_n8(), _esp32_classic())}
for _board in BOARDS.values():
    _avr = _board["platform"].startswith("atmelavr")
    _classic = _board["id"] == "esp32-devkitc-v4-wroom32e-n4"
    _board.update(
        {
            "family": "avr" if _avr else "esp32" if _classic else "esp32-s3",
            "supported": True,
            "category": "microcontroller",
            "interface": ["GPIO", "I2C", "SPI", "UART"],
            "support": {
                "lookup": True,
                "planning": True,
                "firmware": True,
                "simulation": "electrical scenarios",
            },
            "i2c_default": ["20", "21"]
            if _board["id"] == "mega2560-r3"
            else ["A4", "A5"]
            if _avr
            else ["21", "22"]
            if _classic
            else ["8", "9"],
            "native_usb_pins": [] if _avr or _classic else ["19", "20"],
            "jtag_pins": [] if _avr else ["12", "13", "14", "15"] if _classic else ["39", "40", "41", "42"],
            "adc_unit_policy": None if _avr else 1,
            "adc_bits": 10 if _avr else 12,
            "internal_pullup_ohms": 30000 if _avr else 45000,
            "pwm_default_hz": 490 if _avr else 5000,
            "pwm_980_pins": ["4", "13"] if _board["id"] == "mega2560-r3" else ["5", "6"] if _avr else [],
        }
    )
COMPONENTS = {
    "led": {
        "name": "Red indicator LED with external series resistor",
        "roles": {"A": "digital_out"},
        "vf_min_v": 0.0,
        "gpio_limit_ma": 10,
        "sources": ["https://www.kingbrightusa.com/images/catalog/SPEC/WP7113ID.pdf"],
        "assumptions": [
            "Red indicator LED; pessimistic current bound uses Vf=0 and 5% resistor/supply tolerance.",
            "Every LED gets its own external resistor; not for strips or power LEDs.",
        ],
    },
    "button": {
        "name": "Normally open pushbutton to ground",
        "roles": {"SIG": "digital_in"},
        "sources": ["https://docs.arduino.cc/tutorials/generic/digital-input-pullup/"],
        "assumptions": ["Internal pull-up; pressed reads LOW; polling, no debounce or ISR."],
    },
    "potentiometer": {
        "name": "10k ohm linear potentiometer",
        "roles": {"SIG": "adc"},
        "sources": ["https://docs.arduino.cc/built-in-examples/basics/AnalogReadSerial/"],
        "assumptions": [
            "10k, 5% tolerance, endpoints powered at board logic voltage.",
            "No external analog voltage; rail-to-rail wiper output.",
        ],
    },
    "ds18b20": {
        "name": "Analog Devices DS18B20, powered three-wire mode",
        "roles": {"DQ": "onewire"},
        "supply_range_v": [3.0, 5.5],
        "max_current_ma": 1.5,
        "sources": ["https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf"],
        "assumptions": [
            "External 4.7k pull-up to same logic rail; no parasite power.",
            "One probe per pin in this MVP; firmware reads index 0.",
        ],
    },
    "ssd1306-3v3-i2c": {
        "name": "Qualified 128x64 SSD1306 I2C module, 3.3V-only profile",
        "roles": {"SDA": "i2c_sda", "SCL": "i2c_scl"},
        "supply_range_v": [3.3, 3.3],
        "max_current_ma": 30,
        "sources": [
            "https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf",
        ],
        "assumptions": [
            "Profile contract, not universal breakout specs: VCC and pull-ups 3.3V.",
            "User must verify 30mA maximum and 128x64 geometry for actual module.",
            "No onboard pull-ups; generator adds one pair of 4.7k bus pull-ups.",
            "Reject Uno direct connection; level-shifting adapter is future work.",
        ],
    },
}

# Reviewed package data is separate from the fixed firmware driver templates.
for _profile in json.loads(files("gpio_mcp").joinpath("data/i2c_sensors.json").read_text()):
    _kind = _profile.pop("id")
    if _kind in COMPONENTS:
        raise RuntimeError(f"Duplicate component profile: {_kind}")
    COMPONENTS[_kind] = _profile
for _kind, _profile in COMPONENTS.items():
    _i2c = "SDA" in _profile["roles"]
    _profile.setdefault(
        "interface",
        ["I2C"]
        if _i2c
        else ["OneWire"]
        if _kind == "ds18b20"
        else ["ADC"]
        if _kind == "potentiometer"
        else ["GPIO"],
    )
    _profile.setdefault("category", "display" if _i2c else "temperature" if _kind == "ds18b20" else "basic")
    _profile.update(
        {
            "id": _kind,
            "supported": True,
            "support": {
                "lookup": True,
                "planning": True,
                "firmware": True,
                "simulation": "idle load and pull-ups"
                if _i2c or _kind == "ds18b20"
                else "electrical scenario",
            },
        }
    )
    if _i2c:
        _profile.setdefault("default_address", 60)
        _profile.setdefault("addresses", [60, 61])


REFERENCE_BOARDS = {
    p["id"]: p for p in json.loads(files("gpio_mcp").joinpath("data/reference_boards.json").read_text())
}
REFERENCE_COMPONENTS = {
    p["id"]: p for p in json.loads(files("gpio_mcp").joinpath("data/reference_components.json").read_text())
}


def board_profile(board_id: str) -> dict:
    if board_id in REFERENCE_BOARDS:
        raise DesignError(
            "board_reference_only",
            "This board is searchable but needs a reviewed pin/build profile",
            {"board": board_id, "sources": REFERENCE_BOARDS[board_id]["sources"]},
        )
    if board_id not in BOARDS:
        raise DesignError("unknown_board", "Choose an exact supported board ID", {"board": board_id})
    return deepcopy(BOARDS[board_id])


def component_profile(kind: str) -> dict:
    if kind in REFERENCE_COMPONENTS:
        raise DesignError(
            "component_reference_only",
            "This component needs reviewed wiring and driver integration",
            {"kind": kind, "sources": REFERENCE_COMPONENTS[kind]["sources"]},
        )
    if kind not in COMPONENTS:
        raise DesignError("unknown_component", "No curated electrical profile for component", {"kind": kind})
    return deepcopy(COMPONENTS[kind])


def canonical_pin(board: dict, name: str) -> str:
    lookup = str(name).upper()
    if lookup in ("SDA", "SCL"):
        lookup = board["i2c_default"][0 if lookup == "SDA" else 1]
    for p in board["pins"]:
        if lookup in [p["name"].upper(), *(a.upper() for a in p["aliases"])]:
            return p["name"]
    raise DesignError("unknown_pin", "Pin is not exposed on the selected board headers", {"pin": name})
