"""Demonstrate the LED dashboard without SimHub."""

import time

from boot_animation import boot
from frames import apply_frame
from indicators import PitLimiterState, render_dashboard_frame
from led_strip import HD107SStrip
from main import LED_POSITIONS
from timing import wait_for_next_frame


FPS: int = 120
MIN_RPM: int = 8500
MAX_RPM: int = 9500
RPM_STEP: int = 5


def main() -> None:
    frame_period = 1.0 / FPS
    pit_state = PitLimiterState()

    # Increase RPM, hold for one second, then decrease.
    acceleration = list(range(MIN_RPM, MAX_RPM, RPM_STEP))
    hold = [MAX_RPM] * FPS
    deceleration = list(reversed(acceleration))

    rpm_cycle = acceleration + hold + deceleration

    with HD107SStrip(
        led_count=24,
        default_brightness=3,
        led_positions=LED_POSITIONS,
    ) as strip:

        boot(strip, FPS)

        deadline = time.perf_counter() + frame_period

        while True:
            for rpm in rpm_cycle:
                frame = render_dashboard_frame(
                    strip,
                    rpm=rpm,
                    rpm_reference=MAX_RPM,
                    tc_active=True,
                    abs_active=True,
                    green_flag=False,
                    yellow_flag=True,
                    blue_flag=False,
                    white_flag=False,
                    speed=0,
                    pit_limiter=False,
                    pit_limit_speed=80,
                    pit_state=pit_state,
                )

                apply_frame(strip, frame)

                deadline = wait_for_next_frame(deadline, frame_period)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Exiting demo...")