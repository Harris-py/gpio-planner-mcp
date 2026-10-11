# Native wiring format

`netlist.json` is a local, simulator-independent connection list. `wiring.svg` draws each connection in this same file as a terminal-to-terminal wire; a browser or SVG viewer can open it without an account or network access.

```json
{
  "schema_version": 1,
  "format": "gpio-planner-wiring",
  "board": "uno-r3",
  "parts": [
    {"id": "board", "type": "board", "label": "Arduino Uno R3 / ATmega328P", "profile": "uno-r3", "pins": ["2", "5V", "3.3V", "GND"], "properties": {}},
    {"id": "c_start", "type": "button", "label": "start", "pins": ["1", "2"], "properties": {}}
  ],
  "connections": [
    {"from": "board:2", "to": "c_start:1", "color": "green"},
    {"from": "c_start:2", "to": "board:GND", "color": "black"}
  ]
}
```

The example abbreviates the board's terminal list; generated netlists include its exposed canonical GPIOs, supported rail names and ground. An endpoint is `part_id:terminal_name`. IDs are unique, and every connection references a defined terminal. Wire direction is descriptive, not electrical signal direction. Green is a signal wire, red a power wire and black a ground wire.

| Part type | Terminal names | Properties |
| --- | --- | --- |
| `board` | Canonical GPIO names, rail names, `GND` | Exact board profile stored in `profile` |
| `led` | `ANODE`, `CATHODE` | Series resistor is a separate part |
| `button` | `1`, `2` | Normally open contacts; no package-specific leg numbering implied |
| `potentiometer` | `HIGH`, `LOW`, `WIPER` | `resistance_ohms`: 10000 |
| `ds18b20` | `VDD`, `GND`, `DQ` | Powered 3-wire mode |
| `ssd1306-3v3-i2c` | `VCC`, `GND`, `SDA`, `SCL` | `address`: 60 or 61 |
| `resistor` | `1`, `2` | `resistance_ohms`: integer |

`GND` refers to the common ground net, not a unique numbered ground pad. Likewise the S3's `3V3` identifies its 3.3V rail. Verify physical package/module pin positions against the referenced datasheet and the generated assembly guide.

No simulation-only board types, virtual serial-monitor parts, external assets or simulator project settings are emitted. USB serial output comes from the real firmware and can be read with PlatformIO's serial monitor after approved hardware flashing.
