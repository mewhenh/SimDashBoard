# Sim Racing Dashboard

This is the LED controller for a sim racing dashboard I built as a school project.

It runs on a Raspberry Pi and receives telemetry from SimHub over USB. The Pi controls 24 HD107S LEDs using SPI.

## Features

- RPM bar with shift indicator
- Pit limiter with overspeed indication
- Traction control and ABS indicators
- Yellow, blue, white and green flags
- Custom startup animation
- Animated connection status indicators

## Setup

Requires Python 3.10 or newer, SPI enabled on the Raspberry Pi and a configured USB serial connection.

Install the dependencies:

```bash
pip install -r requirements.txt
```

### SimHub message

SimHub has to send one line per update, ending with a newline. The fields are written as `name=value` and separated by semicolons:

```text
rpmLINQ=8500;rpmLegacy=8500;speed=120;...
```

All of these fields are required, the order does not matter:

| Field | Value |
| --- | --- |
| `rpmLINQ`, `rpmLegacy` | Engine RPM |
| `optimalRpmLINQ`, `optimalRpmLegacy` | Optimal shift RPM, 0 if unknown |
| `maxRpmLINQ`, `maxRpmLegacy` | Maximum RPM, 0 if unknown |
| `speed`, `pitLimitSpeed` | Current speed and pit speed limit, in the same unit |
| `pitLimiter` | 1 when the pit limiter is on |
| `tcLINQ`, `absLINQ` | 1 when TC or ABS is active |
| `greenFlag`, `yellowFlag`, `blueFlag`, `whiteFlag` | 1 when the flag is shown |

## Running

Start the dashboard:

```bash
python main.py
```

To test the LEDs without SimHub, run:

```bash
python led_demo.py
```

Press Ctrl+C to stop the program and turn off the LEDs.

## Status colours

When there is no usable telemetry, the outer 4 LEDs on each side show what is wrong:

| Colour | Meaning |
| --- | --- |
| Purple | Wrong data: messages arrive, but fields are missing or the newline at the end is missing |
| Orange | No data: connected, but SimHub is not sending anything |
| Pink | No serial: the serial port is not available |