#!/usr/bin/env python3

import threading

from boot_animation import boot
from led_controller import run_display
from led_strip import HD107SStrip
from telemetry import TelemetryStore, start_serial_reader


# Generate list of LED positions
# Index is the LED number, value is the position in the strip
LED_POSITIONS: list[int] = (
    list(range(4))
    + list(range(6, 22))
    + list(range(24, 28))
)


def main() -> None:
    telemetry = TelemetryStore()
    stop_event = threading.Event()
    reader = start_serial_reader(telemetry, stop_event=stop_event)

    try:
        with HD107SStrip(
            led_count=24,
            default_brightness=3,
            secondary_leds=4,
            third_leds=2,
            led_positions=LED_POSITIONS,
        ) as strip:
            boot(strip, fps=120)
            run_display(strip, telemetry, fps=120)
    finally:
        stop_event.set()
        reader.join()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Exiting...")
        
