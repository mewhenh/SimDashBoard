# Sim Racing Dashboard

This is the LED controller for a sim racing dashboard I built as a school project.

It runs on a Raspberry Pi and receives telemetry from SimHub over USB. The Pi controls 24 HD107S LEDs using SPI.

## Features

- RPM bar with shift indicator
- Pit limiter with overspeed indication
- Traction control and ABS indicators
- Yellow, blue, white and green flags
- Custom startup animation
- Connection status indicators

## Setup

Requires Python 3.10 or newer, SPI enabled on the Raspberry Pi and a configured USB serial connection.

Install the dependencies:

```bash
pip install -r requirements.txt
```

Start the dashboard:

```bash
python main.py
```

To test the LEDs without SimHub, run:

```bash
python led_demo.py
```

Press Ctrl+C to stop the program and turn off the LEDs.