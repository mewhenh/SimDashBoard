"""Convert telemetry into LED patterns. These functions do not send SPI data."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from led_strip import HD107SStrip

from frames import Colour, Frame, OFF, LayeredFrame
from animation_math import clamp

# RPM Bar colours
RPM_BAR_FIRST_COLOUR: Colour = (0, 255, 0)
RPM_BAR_SECOND_COLOUR: Colour = (255, 0, 0)
RPM_BAR_THIRD_COLOUR: Colour = (0, 0, 255)

# Secondary LED colours
TC_COLOUR = (0, 220, 255)
ABS_COLOUR = (255, 0, 200)

# Flags
GREEN_FLAG_COLOUR = (0, 255, 80)
YELLOW_FLAG_COLOUR = (255, 220, 0)
BLUE_FLAG_COLOUR = (0, 100, 255)
WHITE_FLAG_COLOUR = (255, 255, 255)

# System / telemetry states
NO_DATA_COLOUR = (255, 140, 0)
NO_SERIAL_COLOUR = (255, 0, 100)

def draw_rpm_bar(
    frame: LayeredFrame,
    rpm: int,
    rpm_reference: float,
    brightness: int,
    priority: int = 0,
):
    "Draw the RPM bar."
    strip = frame.strip
    if rpm_reference == -1:
        return

    secondary_leds = max(0, strip.secondary_leds)
    start_led = secondary_leds
    end_led = strip.led_count - secondary_leds
    bar_led_count = max(0, end_led - start_led)

    if bar_led_count <= 0:
        return

    rpm_percent = 0.0 if rpm_reference <= 0 else rpm / rpm_reference
    rpm_percent = clamp(rpm_percent, 0.0, 1.0)

    # RPM bar is active from 90% to 99%.
    start_percent = 0.90
    limiter_percent = 0.99

    def clear_bar():
        for led in range(start_led, end_led):
            frame.set_led(led, OFF, 0, priority)

    # Below the activation point, keep the bar off.
    if rpm_percent < start_percent:
        clear_bar()
        return

    # At 99% of the selected RPM reference, the whole bar becomes blue
    if rpm_percent >= limiter_percent:
        for led in range(start_led, end_led):
            frame.set_led(led, RPM_BAR_THIRD_COLOUR, brightness, priority)
        return

    # Remap 90%-99% RPM to 0-100% of the usable LED bar.
    bar_percent = (
        (rpm_percent - start_percent)
        / (limiter_percent - start_percent)
    )
    active_leds = round(clamp(bar_percent, 0.0, 1.0) * bar_led_count)

    """
    Split the bar into 3 segments (green red blue)
    If 1 Led remains, it goes in second segment
    If 2 Leds remain, they go in first and third segments
    """
    base_len, remainder = divmod(bar_led_count, 3)

    first_len = base_len + (1 if remainder == 2 else 0)
    second_len = base_len + (1 if remainder == 1 else 0)

    first_end = first_len
    second_end = first_end + second_len

    for relative_i in range(bar_led_count):
        led = start_led + relative_i

        if relative_i >= active_leds:
            colour = OFF
            level = 0
        elif relative_i < first_end:
            colour = RPM_BAR_FIRST_COLOUR
            level = brightness
        elif relative_i < second_end:
            colour = RPM_BAR_SECOND_COLOUR
            level = brightness
        else:
            colour = RPM_BAR_THIRD_COLOUR
            level = brightness

        frame.set_led(led, colour, level, priority)


class PitLimiterState:
    """History owned by one LED controller, not shared between runs."""

    def __init__(self):
        self.was_on = False
        self.activation_speed = None


def draw_pit_limiter_bar(
    frame: LayeredFrame,
    speed: float,
    pit_limiter: bool,
    pit_limit_speed: float,
    brightness: int,
    priority: int = 5,
    *,
    state: PitLimiterState,
):
    """
    Draw the pit limiter bar.

    - Pit limiter off: leave the bar untouched.
    - Pit limiter on, speed <= pit_limit_speed + 1 (compliant): fixed
      symmetric pattern, measured outward from the centre of the bar
      (distance 0 = the two centre LEDs): on at distance 0, off at
      distances 1-2, on at distances 3-4, off beyond that.
    - Pit limiter on, speed > pit_limit_speed + 1 (over limit): fill
      outward from the centre, using the RPM bar's left-to-right colors.
      The full-bar reference speed is the speed when the limiter was
      switched on, if that speed was above the limit.
    """
    strip = frame.strip

    if pit_limiter and not state.was_on:
        state.activation_speed = speed
    elif not pit_limiter:
        state.activation_speed = None

    state.was_on = pit_limiter

    activation_speed = state.activation_speed

    if not pit_limiter:
        return

    secondary_leds = max(0, strip.secondary_leds)
    start_led = secondary_leds
    end_led = strip.led_count - secondary_leds
    bar_led_count = max(0, end_led - start_led)

    if bar_led_count <= 0:
        return

    # The bar is assumed to have an even LED count.
    half_len = bar_led_count // 2

    def clear_bar():
        for led in range(start_led, end_led):
            frame.set_led(led, OFF, 0, priority)

    if half_len <= 0:
        clear_bar()
        return

    clear_bar()
    base_len, remainder = divmod(bar_led_count, 3)

    first_len = base_len + (1 if remainder == 2 else 0)
    second_len = base_len + (1 if remainder >= 1 else 0)

    first_end = first_len
    second_end = first_end + second_len

    def colour_at(position):
        if position < first_end:
            return RPM_BAR_FIRST_COLOUR
        if position < second_end:
            return RPM_BAR_SECOND_COLOUR
        return RPM_BAR_THIRD_COLOUR

    over_speed = speed - pit_limit_speed

    if over_speed <= 1 or pit_limit_speed <= 0:
        # Within tolerance, or limit unavailable: show the fixed centre pattern.
        # d = distance from the centre (0 = innermost/centre LEDs).
        compliant_on_distances = (0, 3, 4)

        for d in compliant_on_distances:
            if d >= half_len:
                break

            i = half_len - 1 - d
            left_led = start_led + i
            right_led = end_led - 1 - i

            frame.set_led(
                left_led, colour_at(i), brightness, priority
            )
            frame.set_led(
                right_led,
                colour_at(bar_led_count - 1 - i),
                brightness,
                priority,
            )
        return

    # Over the limit beyond tolerance: fill outward from the centre.
    if activation_speed is not None and activation_speed > pit_limit_speed:
        reference_max_speed = activation_speed
    else:
        reference_max_speed = pit_limit_speed + 100

    transition_range = max(
        reference_max_speed - pit_limit_speed - 2,
        1.0,
    )
    percent = clamp((over_speed - 2) / transition_range, 0.0, 1.0)

    active_per_half = round(1 + percent * (half_len - 1))
    active_per_half = max(1, min(half_len, active_per_half))

    for d in range(half_len):
        i = half_len - 1 - d
        left_led = start_led + i
        right_led = end_led - 1 - i

        if d >= active_per_half:
            left_colour = right_colour = OFF
            level = 0
        else:
            left_colour = colour_at(i)
            right_colour = colour_at(bar_led_count - 1 - i)
            level = brightness

        frame.set_led(left_led, left_colour, level, priority)
        frame.set_led(right_led, right_colour, level, priority)


def draw_tc_abs(
    frame: LayeredFrame,
    tc_active: int,
    abs_active: int,
    brightness: int,
    priority: int = 10,
):
    """Draw TC and ABS intervention indicators."""

    strip = frame.strip

    secondary_leds = max(0, strip.secondary_leds)

    if secondary_leds <= 0:
        return

    # TC uses the last outer LED group.
    for led in range(strip.led_count - secondary_leds, strip.led_count):
        active = tc_active == 1
        frame.set_led(
            led,
            TC_COLOUR if active else OFF,
            brightness if active else 0,
            priority,
        )

    # ABS uses the first outer LED group.
    for led in range(secondary_leds):
        active = abs_active == 1
        frame.set_led(
            led,
            ABS_COLOUR if active else OFF,
            brightness if active else 0,
            priority,
        )


def draw_flag_overlay(
    frame: LayeredFrame,
    brightness: int,

    green_flag: bool = False,
    yellow_flag: bool = False,
    blue_flag: bool = False,
    white_flag: bool = False,


    priority: int = 100,
) -> None:
    """
    Apply a high-priority flag overlay to the TC/ABS zones.
    """


    if yellow_flag:
        colour = YELLOW_FLAG_COLOUR
    elif blue_flag:
        colour = BLUE_FLAG_COLOUR
    elif white_flag:
        colour = WHITE_FLAG_COLOUR
    elif green_flag:
        colour = GREEN_FLAG_COLOUR
    else:
        return

    third_leds = max(0, frame.strip.third_leds)

    if third_leds <= 0:
        return

    frame.set_range(
        range(third_leds),
        colour,
        brightness,
        priority,
    )

    frame.set_range(
        range(
            frame.strip.led_count - third_leds,
            frame.strip.led_count,
        ),
        colour,
        brightness,
        priority,
    )


def render_dashboard_frame(
    strip: HD107SStrip,
    rpm: int,
    rpm_reference: float,
    tc_active: int,
    abs_active: int,


    green_flag: bool,
    yellow_flag: bool,
    blue_flag: bool,
    white_flag: bool,

    speed: float,
    pit_limiter: bool,
    pit_limit_speed: float,
    *,
    pit_state: PitLimiterState,
) -> Frame:

    frame = LayeredFrame(strip)

    draw_rpm_bar(frame,
                 rpm,
                 rpm_reference,
                 strip.default_brightness,
                 priority=0)

    draw_pit_limiter_bar(
        frame,
        speed,
        pit_limiter,
        pit_limit_speed,
        strip.default_brightness,
        priority=5,
        state=pit_state)

    draw_tc_abs(
        frame,
        tc_active,
        abs_active,
        priority=10,
        brightness=strip.default_brightness
    )

    draw_flag_overlay(
        frame,
        green_flag=green_flag,
        yellow_flag=yellow_flag,
        blue_flag=blue_flag,
        white_flag=white_flag,
        brightness=strip.default_brightness,
        priority=100,
    )

    return frame.to_frame()


def _render_status_frame(
    strip: HD107SStrip,
    colour: tuple[int, int, int],
) -> Frame:
    """Build a status frame using only the outer LED groups."""
    frame: Frame = [(OFF, 0)] * strip.led_count
    secondary_leds = min(
        max(0, int(strip.secondary_leds)),
        strip.led_count // 2,
    )
    brightness = strip.default_brightness

    for led in range(secondary_leds):
        frame[led] = (colour, brightness)
        frame[strip.led_count - 1 - led] = (colour, brightness)

    return frame


def render_no_data_frame(strip: HD107SStrip) -> Frame:
    """Build the frame shown when serial is connected but no data arrives."""
    return _render_status_frame(strip, NO_DATA_COLOUR)


def render_no_serial_frame(strip: HD107SStrip) -> Frame:
    """Build the frame shown when no serial connection is available."""
    return _render_status_frame(strip, NO_SERIAL_COLOUR)
