# Raspberry Pi LED dashboard

This Python program receives SimHub telemetry and controls the HD107S LEDs.
It does not run the HDMI dashboard. SimHub sends all configured fields at
60 Hz; LED rendering targets 120 Hz so transitions can progress between packets.

## Run

On the configured Raspberry Pi, with `pyserial` and `spidev` installed:

```text
python main.py
python led_test.py
python led_demo.py
```

Run only one hardware program at a time. Ctrl+C stops it and clears the LEDs.
The demo shows an RPM sweep with TC/ABS enabled; pit limiter and flags are off
so they do not cover the RPM bar. The original animations.py command still
starts this demo. Python 3.10 or newer is required by the type notation.

## Where to look

| File | Responsibility |
| --- | --- |
| main.py | Physical LED positions, hardware setup, startup and shutdown |
| led_controller.py | Mode selection and repeated LED updates |
| telemetry.py | Serial reception, parsing, shared store and optional logging |
| telemetry_selection.py | SimHub field names and source priority |
| telemetry_fallbacks.py | Reusable source selection and stale-value history |
| indicators.py | RPM, pit limiter, TC/ABS, flags and error colours |
| boot_animation.py | Four startup phases and their colours/durations |
| frames.py | Per-LED priority, output frames and mode transitions |
| animation_math.py | Clamping and smooth movement calculations |
| timing.py | Waiting for frame deadlines and skipping missed slots |
| led_strip.py | RGB/brightness buffer and SPI packet construction |

display.py and stripClass.py are small compatibility imports for old scripts.
The old large animations.py implementation has been replaced by these modules.

## Follow one RPM value

1. The serial reader receives a newline-terminated text packet.
2. The parser splits semicolon-separated key=value fields into a dictionary.
3. TelemetryStore publishes the values while holding a lock.
4. The controller copies a snapshot, then TelemetrySelector chooses RPM and its reference.
5. draw_rpm_bar converts their ratio into colours for the central 16 LEDs.
6. Other indicators write into the same LayeredFrame; higher priority wins.
7. A mode transition may blend this frame with a previously buffered frame.
8. apply_frame updates the strip buffer; the driver constructs and sends SPI bytes.

`**values` in the controller expands a dictionary into named function arguments.
It is equivalent to writing rpm=values['rpm'], speed=values['speed'], etc.
The enum contains named operating states; auto() supplies their internal values.
Type annotations describe expected values; they are not automatic validation.

## State ownership

- The receiver owns incoming data; its lock protects shared reads and writes.
- Each controller creates its own selector, fallback history and pit-limiter state.
- A fallback remembers values only when its source is examined, preserving the original policy.
- Pit-limiter activation speed survives temporary mode changes, as before.
- A LayeredFrame belongs to one rendered frame. Equal priority means the later write wins.
- The strip owns the buffered RGB and brightness values sent to SPI.

## Existing behaviour deliberately retained

- Layout: 4 outer LEDs, 16 central LEDs, 4 outer LEDs; virtual gaps at positions 4-5 and 22-23.
- RPM bar: 90%-99% of the selected reference, then solid blue.
- Reference priority: optimalRpmLINQ, optimalRpmLegacy, 95% of maxRpmLINQ, 95% of maxRpmLegacy.
- RPM priority: rpmLINQ, then rpmLegacy. No usable source returns -1.
- Stale RPM: reject a source unchanged for 30 seconds when other fields changed within 2 seconds.
- Priorities: RPM 0, pit limiter 5, TC/ABS 10, flags 100.
- Flag precedence: yellow, blue, white, green.
- Unknown/nonpositive pit limit produces the fixed centre pattern.
- Mode transition: 0.75 seconds. Data timeout: 2 seconds.

The stale-RPM rule is a heuristic. Constant legitimate RPM can be rejected;
an old source can become eligible again when other-field activity stops.
Positive stale maximum/optimal RPM values are not detected by this rule.
Changing that requires evidence about available game/source-validity fields.

## Intentional corrections

- All indicators read one telemetry snapshot per frame.
- Invalid lines containing no fields no longer refresh the data timer.
- Serial fragments are accumulated until a newline arrives; the buffer is bounded.
- Elapsed time uses a monotonic clock; logs retain calendar/Unix timestamps.
- A common scheduler skips missed deadlines rather than replaying old frames.
- The reader is stopped before its log is closed during shutdown.
- The LED test sleeps while holding its colour instead of continuously using CPU.

The parser still merges fields and does not enforce a full packet schema.
Record the actual SimHub output before tightening validation. An open local
serial device does not prove that SimHub is connected or sending valid data.

## Checks and remaining hardware verification

Run `python -m unittest discover -s tests -v` on a PC or Pi; hardware is not needed.
During the refactor, output was compared with the saved original for 491 boot
samples, 1,000 combined indicator frames and 100 transition samples.
These checks establish calculated output equivalence, not physical timing.

On the Pi, check startup, ordinary driving, overlapping flags, pit limiter,
game switching, cable loss/reconnection and Ctrl+C cleanup. Measure timing under
actual load before making latency or reliability claims in the school report.
