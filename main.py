#!/usr/bin/env python3

import threading

from boot_animation import boot
from led_controller import run_display
from led_strip import HD107SStrip
from telemetry import TelemetryStore, start_serial_reader


# LED order follows the physical layout: 4 LEDs, a gap, 16 LEDs, a gap, 4 LEDs.
# Positions 4-5 and 22-23 represent the physical gaps.
LED_POSITIONS = (
    list(range(4))
    + list(range(6, 22))
    + list(range(24, 28))
)


def main():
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
        telemetry.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Exiting...")
        
