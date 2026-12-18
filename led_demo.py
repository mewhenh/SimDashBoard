"""Show the RPM bar without SimHub. Run on the Raspberry Pi; Ctrl+C stops it."""
import time
from boot_animation import boot
from frames import apply_frame
from indicators import PitLimiterState, render_dashboard_frame
from led_strip import HD107SStrip
from main import LED_POSITIONS
from timing import wait_for_next_frame


def main():
    fps = 120
    state = PitLimiterState()
    with HD107SStrip(24, default_brightness=3, led_positions=LED_POSITIONS) as strip:
        boot(strip, fps)
        deadline = time.perf_counter() + 1 / fps
        while True:
            for rpm in list(range(7000, 9500, 15)) + [9500] * fps + list(range(9500, 6999, -15)):
                frame = render_dashboard_frame(
                    strip, rpm=rpm, rpm_reference=9500, tc_active=1, abs_active=1,
                    green_flag=False, yellow_flag=True, blue_flag=False, white_flag=False,
                    speed=0, pit_limiter=False, pit_limit_speed=80, pit_state=state,
                )
                apply_frame(strip, frame)
                deadline = wait_for_next_frame(deadline, 1 / fps)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
