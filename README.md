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

### SimHub

You need [TeamLINQ](https://store.lsr.gg/pages/lovely-plugin) by Lovely Sim Racing, most of the values come from it.

1. Enable "Custom serial devices" under "Add/remove features".
2. Go to "Custom serial devices" and add a new serial device if you don't have one yet.
3. Leave everything as is, except for:
   - turn on automatic reconnect
   - select the correct serial port
   - turn on update messages and set them to 60 Hz
4. Click the edit button, turn on JS and paste this code:

```js
return [
  'speed=' + $prop('LovelyPlugin.TeamLINQ.Info.Speed'),

  'rpmLINQ=' + $prop('LovelyPlugin.TeamLINQ.Info.Rpms'),
  'rpmLegacy=' + $prop('Rpms'),
  
  'tcLINQ=' + $prop('LovelyPlugin.TeamLINQ.Vehicle.TCActive'),
  
  'absLINQ=' + $prop('LovelyPlugin.TeamLINQ.Vehicle.ABSActive'),
  
  'optimalRpmLINQ=' + $prop('LovelyPlugin.TeamLINQ.Info.RpmsRedLine'),
  'optimalRpmLegacy=' + $prop('CarSettings_RedLineRPM'),
  'maxRpmLINQ=' + $prop('LovelyPlugin.TeamLINQ.Info.RpmsMax'),
  'maxRpmLegacy=' + $prop('CarSettings_MaxRPM'),
  
  'greenFlag=' + $prop('LovelyPlugin.TeamLINQ.Flag.Green'),
  'yellowFlag=' + $prop('LovelyPlugin.TeamLINQ.Flag.Yellow'),
  'blueFlag=' + $prop('LovelyPlugin.TeamLINQ.Flag.Blue'),
  'whiteFlag=' + $prop('LovelyPlugin.TeamLINQ.Flag.White'),
  
  'pitLimiter=' + $prop('LovelyPlugin.TeamLINQ.Info.PitLimiterOn'),
  'pitLimitSpeed=' + $prop('LovelyPlugin.TeamLINQ.Info.PitLimiterSpeed'),
  
].join(';') + '\n';
```

Don't remove any of the lines, the Pi needs all of them.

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