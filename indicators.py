"""Convert telemetry into LED patterns. These functions do not send SPI data."""
from __future__ import annotations
from collections.abc import Iterable

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from led_strip import HD107SStrip

from frames import Colour, Frame, OFF, LayeredFrame
from animation_math import clamp

# RPM Bar
RPM_LOW_COLOUR: Colour = (0, 255, 0)
RPM_MID_COLOUR: Colour = (255, 0, 0)
RPM_HIGH_COLOUR: Colour = (0, 0, 255)
RPM_SHIFT_COLOUR: Colour = (0, 0, 255)

# Secondary LED
TC_COLOUR: Colour = (0, 220, 255)
ABS_COLOUR: Colour = (255, 0, 200)

# Flags
GREEN_FLAG_COLOUR: Colour = (0, 255, 80)
YELLOW_FLAG_COLOUR: Colour = (255, 220, 0)
BLUE_FLAG_COLOUR: Colour = (0, 100, 255)
WHITE_FLAG_COLOUR: Colour = (255, 255, 255)

# Connection status
NO_DATA_COLOUR: Colour = (255, 140, 0)
NO_SERIAL_COLOUR: Colour = (255, 0, 100)

# RPM range of the RPM bar used
RPM_START_RATIO: float = 0.90
RPM_SHIFT_RATIO: float = 0.99

# Priorities
RPM_PRIORITY: int = 0
PIT_LIMITER_PRIORITY: int = 5
ASSIST_PRIORITY: int = 10
FLAG_PRIORITY: int = 100

def _bar_leds_center(strip: HD107SStrip) -> range:
    """Return the indices of the central LED bar."""

    outer_leds = max(0, strip.secondary_leds)
    return range(outer_leds, strip.led_count - outer_leds)

def _bar_colours(led_count: int) -> list[Colour]:
    """Divide the bar into three approximately equal colour segments."""

    outer_length = round(led_count / 3)
    middle_length = led_count - 2 * outer_length

    return (
        [RPM_LOW_COLOUR] * outer_length
        + [RPM_MID_COLOUR] * middle_length
        + [RPM_HIGH_COLOUR] * outer_length
    )

def draw_rpm_bar(
    frame: LayeredFrame,
    rpm: float,
    rpm_reference: float,
    brightness: int,
    priority: int,
) -> None:
    """Display engine RPM relative to the selected shift reference."""

    if rpm_reference <= 0:
        return

    bar = _bar_leds_center(frame.strip)
    rpm_ratio = rpm / rpm_reference

    if rpm_ratio < RPM_START_RATIO:
        frame.set_range(bar, OFF, 0, priority)
        return

    if rpm_ratio >= RPM_SHIFT_RATIO:
        frame.set_range(bar, RPM_SHIFT_COLOUR, brightness, priority)
        return

    # Map the active RPM range to the length of the LED bar.
    progress = (
        (rpm_ratio - RPM_START_RATIO)
        / (RPM_SHIFT_RATIO - RPM_START_RATIO)
    )

    active_leds = round(progress * len(bar))
    colours = _bar_colours(len(bar))

    for position, led in enumerate(bar):
        if position < active_leds:
            frame.set_led(led, colours[position], brightness, priority)
        else:
            frame.set_led(led, OFF, 0, priority)


class PitLimiterState:
    """Remember the speed at which the pit limiter was activated"""

    def __init__(self) -> None:
        self.activation_speed: float | None = None


def draw_pit_limiter_bar(
    frame: LayeredFrame,
    speed: float,
    pit_limiter: bool,
    pit_limit_speed: float,
    brightness: int,
    priority: int,
    *,
    state: PitLimiterState,
) -> None:
    """Show a fixed pattern near the pit limit or a centre-out bar above it."""

    if not pit_limiter:
        state.activation_speed = None
        return

    if state.activation_speed is None:
        state.activation_speed = speed

    bar = _bar_leds_center(frame.strip)
    half_length = len(bar) // 2

    # Clear the underlying RPM bar.
    frame.set_range(bar, OFF, 0, priority)

    if half_length == 0:
        return

    colours = _bar_colours(len(bar))
    excess_speed = speed - pit_limit_speed

    lit_distances: Iterable[int]

    if pit_limit_speed <= 0 or excess_speed <= 1:
        # Fixed pattern when within tolerance or the limit is unknown.
        lit_distances = (0, 3, 4)

    else:
        # Use the excess speed at activation as the full-bar reference.
        full_bar_excess = state.activation_speed - pit_limit_speed

        if full_bar_excess <= 0:
            full_bar_excess = 100.0

        fill_start = 2.0
        fill_range = max(full_bar_excess - fill_start, 1.0)

        progress = clamp(
            (excess_speed - fill_start) / fill_range,
            0.0,
            1.0,
        )

        lit_pairs = round(1 + progress * (half_length - 1))
        lit_distances = range(lit_pairs)

    # Draw symmetrical LED pairs from the centre outwards.
    for distance in lit_distances:
        if distance >= half_length:
            continue

        left = half_length - 1 - distance
        right = len(bar) - 1 - left

        frame.set_led(bar[left], colours[left], brightness, priority)
        frame.set_led(bar[right], colours[right], brightness, priority)


def draw_tc_abs(
    frame: LayeredFrame,
    tc_active: bool,
    abs_active: bool,
    brightness: int,
    priority: int,
) -> None:
    """Display ABS on the left and traction control on the right."""

    strip = frame.strip
    count = max(0, strip.secondary_leds)

    left_leds = range(count)
    right_leds = range(strip.led_count - count, strip.led_count)

    frame.set_range(
        left_leds,
        ABS_COLOUR if abs_active else OFF,
        brightness if abs_active else 0,
        priority,
    )

    frame.set_range(
        right_leds,
        TC_COLOUR if tc_active else OFF,
        brightness if tc_active else 0,
        priority,
    )


def draw_flag_overlay(
    frame: LayeredFrame,
    brightness: int,
    priority: int,
    
    green_flag: bool = False,
    yellow_flag: bool = False,
    blue_flag: bool = False,
    white_flag: bool = False,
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

    count = max(0, frame.strip.third_leds)
    led_count = frame.strip.led_count

    left_leds = range(count)
    right_leds = range(led_count - count, led_count)

    frame.set_range(left_leds, colour, brightness, priority)
    frame.set_range(right_leds, colour, brightness, priority)


def render_dashboard_frame(
    strip: HD107SStrip,
    rpm: float,
    rpm_reference: float,
    tc_active: bool,
    abs_active: bool,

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
    brightness = strip.default_brightness

    draw_rpm_bar(
        frame,
        rpm,
        rpm_reference,
        brightness,
        priority=RPM_PRIORITY,
    )

    draw_pit_limiter_bar(
        frame,
        speed,
        pit_limiter,
        pit_limit_speed,
        brightness,
        priority=PIT_LIMITER_PRIORITY,
        state=pit_state,
    )

    draw_tc_abs(
        frame,
        tc_active,
        abs_active,
        brightness,
        priority=ASSIST_PRIORITY,
    )

    draw_flag_overlay(
        frame,
        brightness,
        green_flag=green_flag,
        yellow_flag=yellow_flag,
        blue_flag=blue_flag,
        white_flag=white_flag,
        priority=FLAG_PRIORITY,
    )

    return frame.to_frame()


def _render_status_frame(
    strip: HD107SStrip,
    colour: Colour,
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
