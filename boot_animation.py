"""Startup sequence. The serial reader continues receiving during this sequence."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from led_strip import HD107SStrip

import time
from animation_math import clamp, ease_in_out, ease_in_bounce
from frames import Colour
from timing import wait_for_next_frame

BOOT_COLOR_DOT = (0, 200, 255)
BOOT_COLOR_BACKGROUND = (0, 8, 15)
BOOT_GLOW_RADIUS = 2.0

# Boot phase durations
PHASE_1_DURATION = 0.8
HOLD_DURATION     = 0.5
PHASE_2_DURATION = 2
PHASE_3_DURATION = 0.8
PHASE_4_DURATION = 0.8

BOOT_ANIMATION_TIME = (
    PHASE_1_DURATION
    + HOLD_DURATION
    + PHASE_2_DURATION
    + PHASE_3_DURATION
    + PHASE_4_DURATION
)

def apply_list_colours(strip: HD107SStrip, led_colours, brightness):
    """Apply one Colour tuple per LED to the strip."""
    if led_colours is None:
        raise ValueError("boot_animation() returned no LED colours")

    if len(led_colours) != len(strip.led_positions):
        raise ValueError(
            f"Expected {len(strip.led_positions)} LED colours, "
            f"got {len(led_colours)}"
        )

    strip.clear()
    for led_index, colour in enumerate(led_colours):
        strip.set_rgb(led_index, colour, brightness)
    strip.apply()


def boot_animation(strip: HD107SStrip, elapsed: float):
    if elapsed < PHASE_1_DURATION:
        phase_t = elapsed / PHASE_1_DURATION
        return boot_phase_1(strip, phase_t)

    elapsed -= PHASE_1_DURATION
    if elapsed < HOLD_DURATION:
        return boot_phase_1(strip, 1.0)

    elapsed -= HOLD_DURATION
    if elapsed < PHASE_2_DURATION:
        phase_t = elapsed / PHASE_2_DURATION
        return boot_phase_2(strip, phase_t)

    elapsed -= PHASE_2_DURATION
    if elapsed < PHASE_3_DURATION:
        phase_t = elapsed / PHASE_3_DURATION
        return boot_phase_3(strip, phase_t)

    elapsed -= PHASE_3_DURATION
    phase_t = min(1.0, elapsed / PHASE_4_DURATION)
    return boot_phase_4(strip, phase_t)


def boot_phase_1(strip: HD107SStrip, progress: float) -> list[Colour]:
    """render first boot phase, where two dots the ends of the strip fade in"""
    glow_radius = BOOT_GLOW_RADIUS

    first_dot_position = float(strip.led_positions[0])
    second_dot_position = float(strip.led_positions[-1])

    # Non-linear fade-in with a settle-bounce at the end.
    brightness = ease_in_bounce(progress, bounce_count=1, first_phase_factor=1.5, first_phase_fraction=0.7)

    leds: list[Colour] = []

    for led_position in strip.led_positions:
        first_distance = abs(led_position - first_dot_position)
        second_distance = abs(led_position - second_dot_position)

        first_glow = max(0.0, 1.0 - first_distance / glow_radius)
        second_glow = max(0.0, 1.0 - second_distance / glow_radius)

        glow = max(first_glow, second_glow)

        leds.append(
            (
                clamp(int(BOOT_COLOR_DOT[0] * glow * brightness), 0, 255),
                clamp(int(BOOT_COLOR_DOT[1] * glow * brightness), 0, 255),
                clamp(int(BOOT_COLOR_DOT[2] * glow * brightness), 0, 255),
            )
        )

    return leds


def boot_phase_2(strip: HD107SStrip, progress: float) -> list[Colour]:
    """render second boot phase, where a dot moves from the first LED to the middle of the strip"""
    glow_radius = BOOT_GLOW_RADIUS

    half_count = strip.led_count // 2
    first_position = strip.led_positions[0]
    middle_position = strip.led_positions[half_count - 1]

    position = (
        ease_in_bounce(progress, bounce_count=2, first_phase_factor=1.05, first_phase_fraction=0.4)
        * (middle_position - first_position)
        + first_position
    )

    # Start fully black so no entry is ever None (e.g. the middle LED of an odd-length strip).
    leds: list[Colour] = [(0, 0, 0)] * strip.led_count

    # Render the animation on the first half
    for i in range(half_count):
        led_position = strip.led_positions[i]

        # Background fills everything up to the dot.
        color: Colour = BOOT_COLOR_BACKGROUND if led_position <= position else (0, 0, 0)

        # Add the glowing dot.
        distance = abs(led_position - position)
        glow = max(0.0, 1.0 - distance / glow_radius)

        if glow > 0:
            color = (
                min(255, color[0] + int(BOOT_COLOR_DOT[0] * glow)),
                min(255, color[1] + int(BOOT_COLOR_DOT[1] * glow)),
                min(255, color[2] + int(BOOT_COLOR_DOT[2] * glow)),
            )

        leds[i] = color

    # Mirror the first half onto the second half
    for i in range(half_count):
        leds[strip.led_count - 1 - i] = leds[i]

    return leds


def boot_phase_3(strip: HD107SStrip, progress: float) -> list[Colour]:
    """render third boot phase, where a dot moves from the middle of the strip to the first LED"""
    glow_radius = BOOT_GLOW_RADIUS
    half_count = strip.led_count // 2
    secondary_count = strip.secondary_leds

    # Dot eases from the middle to the first LED, crossing any virtual gaps.
    first_position = strip.led_positions[0]
    middle_position = strip.led_positions[half_count - 1]
    position = middle_position - ease_in_out(progress) * (
        middle_position - first_position
    )

    # Start with the static background across the whole strip.
    leds: list[Colour] = [BOOT_COLOR_BACKGROUND] * strip.led_count

    # LEDs that have already been reached by the dot stay lit.
    for i in range(half_count):
        led_position = strip.led_positions[i]

        # Once the dot has passed this LED, make it permanently the dot colour.
        if i < secondary_count and position <= led_position:
            leds[i] = BOOT_COLOR_DOT
            continue

        # Render the moving glow.
        distance = abs(led_position - position)
        glow = max(0.0, 1.0 - distance / glow_radius)

        # Add the glow on top of the background.
        leds[i] = (
            min(255, BOOT_COLOR_BACKGROUND[0] + int(BOOT_COLOR_DOT[0] * glow)),
            min(255, BOOT_COLOR_BACKGROUND[1] + int(BOOT_COLOR_DOT[1] * glow)),
            min(255, BOOT_COLOR_BACKGROUND[2] + int(BOOT_COLOR_DOT[2] * glow)),
        )

    # Mirror the first half onto the second half.
    for i in range(half_count):
        leds[strip.led_count - 1 - i] = leds[i]

    return leds


def boot_phase_4(strip: HD107SStrip, t: float) -> list[Colour]:
    """render fourth boot phase, where the whole strip fades out to black"""
    # Linearly fade background from full brightness to off.
    brightness = max(0.0, 1.0 - t)

    faded: Colour = (
        int(BOOT_COLOR_BACKGROUND[0] * brightness),
        int(BOOT_COLOR_BACKGROUND[1] * brightness),
        int(BOOT_COLOR_BACKGROUND[2] * brightness),
    )

    # Fill the entire strip with the fading colour.
    leds: list[Colour] = [faded] * strip.led_count

    # Keep the secondary LEDs at the dot colour on both ends.
    for i in range(strip.secondary_leds):
        leds[i] = BOOT_COLOR_DOT
        leds[strip.led_count - 1 - i] = BOOT_COLOR_DOT

    return leds


def boot(strip: HD107SStrip, fps):
    frame_period = 1.0 / fps
    boot_start = time.perf_counter()
    next_deadline = boot_start + frame_period

    while True:
        frame_start = time.perf_counter()

        elapsed = frame_start - boot_start
        if elapsed >= BOOT_ANIMATION_TIME:
            break

        led_list = boot_animation(strip, elapsed)

        apply_list_colours(strip, led_list, strip.default_brightness)

        frame_time = time.perf_counter() - frame_start

        if frame_time > frame_period:
            print(
                f"WARNING: Boot animation frame took "
                f"{frame_time * 1000:.2f} ms "
                f"(target: {frame_period * 1000:.2f} ms)"
            )

        next_deadline = wait_for_next_frame(
            next_deadline,
            frame_period,
        )

    # Leave a deterministic final boot frame buffered.  The next mode can
    # then transition from exactly what the user saw, even if a frame deadline
    # was missed at the end of boot.
    apply_list_colours(
        strip,
        boot_animation(strip, BOOT_ANIMATION_TIME),
        strip.default_brightness,
    )
