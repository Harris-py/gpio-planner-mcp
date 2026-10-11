# Profile provenance and policy

Profile review date: 2026-10-11. Sources are linked rather than bundled. Runtime is offline and does not silently update electrical facts from web results.

## Board sources

- [Arduino Uno R3 pinout](https://content.arduino.cc/assets/Pinout-UNOrev3_latest.pdf): digital/analog aliases, PWM pads, I2C mapping and documented current guidance.
- [Arduino Uno documentation](https://docs.arduino.cc/hardware/uno-rev3/): board identity and hardware references.
- [Espressif S3 DevKitC-1 v1.1 guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html): exposed header pins, N8R8 module combination, onboard RGB LED revision and octal-memory exclusions.
- [Espressif S3 GPIO reference](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html): ADC mapping, GPIO matrix, boot strapping and USB restrictions.
- [Pinned PlatformIO S3 base board definition](https://github.com/platformio/platform-espressif32/blob/v6.12.0/boards/esp32-s3-devkitc-1.json): default N8 profile. Generated config explicitly adds N8R8 octal PSRAM settings.
- [Pinned Arduino-ESP32 S3 variant](https://github.com/espressif/arduino-esp32/blob/2.0.17/variants/esp32s3/pins_arduino.h): I2C defaults. Its built-in RGB alias differs from PCB v1.1; generated code does not use that alias.

The chosen S3 profile preserves native USB and external JTAG by default. Disabling preservation intentionally releases their pins. Boot straps, serial bridge, memory and onboard RGB LED remain hard exclusions. ADC1-only allocation is an MVP policy, even if another driver/core configuration could support ADC2.

## Component sources

- [Kingbright WP7113ID LED datasheet](https://www.kingbrightusa.com/images/catalog/SPEC/WP7113ID.pdf): red indicator LED reference. The modeled current upper bound deliberately uses zero forward drop, 5% low resistor value and 5% high supply; it is more conservative than a typical-drop estimate. The 10mA cap is project policy.
- [Arduino internal pull-up example](https://docs.arduino.cc/tutorials/generic/digital-input-pullup/): normally open button wiring and active-low logic.
- [Arduino analog input example](https://docs.arduino.cc/built-in-examples/basics/AnalogReadSerial/): potentiometer topology. Fixed 10k and 5% tolerance are this profile's contract.
- [Analog Devices DS18B20 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf): supply range, active current and powered 1-Wire topology. The model includes a conservative pull-up current contribution.
- [SSD1306 controller datasheet](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf): controller reference. It does not establish a universal breakout module specification. This project's module contract is 3.3V, 128x64, maximum assumed 30mA, addresses 0x3c/0x3d and no onboard pull-ups. Actual module qualification is required.

## Power policies

The planner assumes USB-powered boards and one common logic domain. Uno 3.3V uses the documented 50mA budget. Uno 5V and both modeled S3 rails use a 100mA external-load budget as a conservative project policy, not a measured regulator rating. GPIO aggregate load is capped at 40mA, and S3 individual modeled LED loads at 10mA. These checks do not replace a regulator/port-group/transient/thermal analysis.

Generated plans carry these assumptions so the user sees their practical boundaries. No profile promises to infer regulator capacity from a clone board, qualify an unknown sensor module, or establish that real wiring matches a diagram.


## Expanded library

Version 0.4 adds Nano, Mega 2560, classic ESP32 WROOM-32E-N4 and S3 N8 executable profiles, plus nine qualified 3.3V I2C sensors. The [library guide](LIBRARY.md) lists contracts, addresses, driver versions, support boundaries and extension steps. Every searchable entry includes source links. Documentation references retain unknown electrical fields and cannot generate wiring.
