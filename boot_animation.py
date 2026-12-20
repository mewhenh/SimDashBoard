"""Startup animation for the LED strip."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from animation_math import clamp, ease_in_out, ease_in_bounce, lerp
from frames import Colour, OFF, apply_frame
from timing import wait_for_next_frame

if TYPE_CHECKING:
    from led_strip import HD107SStrip


# Animation appearance
DOT_COLOUR: Colour = (0, 200, 255)
BACKGROUND_COLOUR: Colour = (0, 8, 15)
GLOW_RADIUS: float = 2.0

# Phase durations in seconds
PHASE_1_DURATION: float = 0.8
HOLD_DURATION: float = 0.5
PHASE_2_DURATION: float = 2.0
PHASE_3_DURATION: float = 0.8
PHASE_4_DURATION: float = 0.8

BOOT_DURATION: float = (
    PHASE_1_DURATION
    + HOLD_DURATION
    + PHASE_2_DURATION
    + PHASE_3_DURATION
    + PHASE_4_DURATION
)

def _glow_colour(
    distance: float,
    background: Colour = OFF,
    intensity: float = 1.0,
) -> Colour:
    """Add the dot's glow to an LED's background colour."""

    glow = max(0.0, 1.0 - distance / GLOW_RADIUS)

    if glow == 0.0:
        return background

    def channel(index: int) -> int:
        extra = int(DOT_COLOUR[index] * glow * intensity)
        return clamp(background[index] + extra, 0, 255)

    return channel(0), channel(1), channel(2)


def boot_animation(strip: HD107SStrip, elapsed: float) -> list[Colour]:
    # phase 1
    if elapsed < PHASE_1_DURATION:
        progress = elapsed / PHASE_1_DURATION
        return boot_phase_1(strip, progress)

    # return end of phase 1 if we are in the hold period
    elapsed -= PHASE_1_DURATION
    if elapsed < HOLD_DURATION:
        return boot_phase_1(strip, 1.0)

    # phase 2
    elapsed -= HOLD_DURATION
    if elapsed < PHASE_2_DURATION:
        progress = elapsed / PHASE_2_DURATION
        return boot_phase_2(strip, progress)

    # phase 3
    elapsed -= PHASE_2_DURATION
    if elapsed < PHASE_3_DURATION:
        progress = elapsed / PHASE_3_DURATION
        return boot_phase_3(strip, progress)

    # phase 4
    elapsed -= PHASE_3_DURATION
    progress = min(1.0, elapsed / PHASE_4_DURATION)
    return boot_phase_4(strip, progress)


def boot_phase_1(strip: HD107SStrip, progress: float) -> list[Colour]:
    """Fade in two glowing dots at opposite ends of the strip."""

    left_dot = strip.led_positions[0]
    right_dot = strip.led_positions[-1]

    intensity = ease_in_bounce(
        progress,
        bounce_count=1,
        initial_target=1.5,
        initial_duration_fraction=0.7,
    )

    leds: list[Colour] = []

    for led_position in strip.led_positions:
        distance = min(
            abs(led_position - left_dot),
            abs(led_position - right_dot),
        )

        leds.append(_glow_colour(distance, intensity=intensity))

    return leds


def boot_phase_2(strip: HD107SStrip, progress: float) -> list[Colour]:
    """Move both dots towards the centre, leaving a dim background."""

    half_count = strip.led_count // 2

    first_position = strip.led_positions[0]
    middle_position = strip.led_positions[half_count - 1]

    movement = ease_in_bounce(
        progress,
        bounce_count=2,
        initial_target=1.05,
        initial_duration_fraction=0.4,
    )

    position = lerp(first_position, middle_position, movement)

    leds: list[Colour] = [OFF] * strip.led_count

    for i in range(half_count):
        led_position = strip.led_positions[i]

        background = BACKGROUND_COLOUR if led_position <= position else OFF
        distance = abs(led_position - position)

        colour = _glow_colour(distance, background)

        leds[i] = colour
        leds[-1 - i] = colour

    return leds


def boot_phase_3(strip: HD107SStrip, progress: float) -> list[Colour]:
    """Move the dots outwards and illuminate the outer LED groups."""

    half_count = strip.led_count // 2

    first_position = strip.led_positions[0]
    middle_position = strip.led_positions[half_count - 1]

    movement = ease_in_out(progress)
    position = lerp(middle_position, first_position, movement)

    leds: list[Colour] = [BACKGROUND_COLOUR] * strip.led_count

    for i in range(half_count):
        led_position = strip.led_positions[i]

        # Outer LEDs stay illuminated once the dot reaches them.
        if i < strip.secondary_leds and position <= led_position:
            colour = DOT_COLOUR
        else:
            distance = abs(led_position - position)
            colour = _glow_colour(distance, BACKGROUND_COLOUR)

        leds[i] = colour
        leds[-1 - i] = colour

    return leds


def boot_phase_4(
    strip: HD107SStrip,
    progress: float,
) -> list[Colour]:
    """Fade out the background while keeping the outer LEDs illuminated."""

    intensity = ease_in_out(1.0 - progress)

    faded: Colour = (
        int(BACKGROUND_COLOUR[0] * intensity),
        int(BACKGROUND_COLOUR[1] * intensity),
        int(BACKGROUND_COLOUR[2] * intensity),
    )

    leds: list[Colour] = [faded] * strip.led_count

    for i in range(strip.secondary_leds):
        leds[i] = DOT_COLOUR
        leds[-1 - i] = DOT_COLOUR

    return leds


def _apply_boot_frame(strip: HD107SStrip, elapsed: float) -> None:
    """Calculate and display the current boot animation frame."""

    colours = boot_animation(strip, elapsed)

    frame = [
        (colour, strip.default_brightness)
        for colour in colours
    ]

    apply_frame(strip, frame)

def boot(strip: HD107SStrip, fps: int) -> None:
    """Play the complete startup animation."""

    if fps <= 0:
        raise ValueError("FPS must be positive")

    frame_period = 1.0 / fps
    start_time = time.perf_counter()
    deadline = start_time + frame_period

    while True:
        elapsed = time.perf_counter() - start_time

        if elapsed >= BOOT_DURATION:
            break

        _apply_boot_frame(strip, elapsed)

        deadline = wait_for_next_frame(deadline, frame_period)

    # Ensure the dashboard transition starts from the final boot frame.
    _apply_boot_frame(strip, BOOT_DURATION)
