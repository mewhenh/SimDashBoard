"""Build LED frames, combine priorities, and interpolate mode transitions."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from led_strip import HD107SStrip

import time
from animation_math import clamp, ease_in_out

Colour = tuple[int, int, int]
Frame = list[tuple[Colour, int]]
OFF: Colour = (0, 0, 0)

class LayeredFrame:
    """A per-LED frame where higher-priority layers win.

    A layer can turn an LED off by using ``OFF`` and brightness ``0``.  That
    is intentionally different from not writing a layer at all: it lets a
    flag or warning suppress a lower-priority indicator.
    """

    def __init__(self, strip):
        self.strip = strip
        self._colours = [OFF] * self.strip.led_count
        self._brightness = [0] * self.strip.led_count
        self._priorities = [-1] * self.strip.led_count

    def set_led(
        self,
        led: int,
        colour: tuple[int, int, int],
        brightness: int,
        priority: int,
    ) -> None:
        "Set a single LED to the given colour, brightness, and priority."
        # Equal priority: the later drawing operation wins.
        if priority >= self._priorities[led]:
            self._colours[led] = colour
            self._brightness[led] = brightness
            self._priorities[led] = priority

    def set_range(
        self,
        leds,
        colour: tuple[int, int, int],
        brightness: int,
        priority: int,
    ) -> None:
        "Set a range of LEDs to the same colour, brightness, and priority."
        for led in leds:
            self.set_led(led, colour, brightness, priority)

    def to_frame(self) -> Frame:
        """Return this rendered frame without sending it to the strip."""
        return list(zip(self._colours, self._brightness))


def current_frame(strip: HD107SStrip) -> Frame:
    """Snapshot the exact frame currently buffered on the LED strip."""
    return [
        ((red, green, blue), brightness)
        for red, green, blue, brightness in strip.leds
    ]


class FrameTransition:
    """A non-blocking transition from a captured frame to a moving destination.

    ``source`` is the frame that was visible when the transition started.
    The caller continues rendering the destination frame normally and uses
    :meth:`render` to continue interpolating colour and brightness.
    """

    def __init__(self, source, started_at, duration):
        self.source = source
        self.started_at = started_at
        self.duration = duration

    def render(self, destination: Frame, now: float | None = None) -> tuple[Frame, bool]:
        if now is None:
            now = time.perf_counter()

        if self.duration <= 0:
            return destination, True

        progress = clamp((now - self.started_at) / self.duration, 0.0, 1.0)

        frame = _interpolate_frame(self.source, destination, progress)
        return frame, progress >= 1.0


def begin_frame_transition(
    strip: HD107SStrip,
    duration: float = 0.6,
) -> FrameTransition | None:
    """Capture the currently buffered frame without blocking the update loop."""
    if duration <= 0:
        return None

    return FrameTransition(
        source=current_frame(strip),
        started_at=time.perf_counter(),
        duration=duration,
    )


def apply_frame(strip: HD107SStrip, frame: Frame) -> None:
    """Buffer and send a complete frame to the strip."""
    if len(frame) != strip.led_count:
        raise ValueError(
            f"Expected {strip.led_count} LEDs, got {len(frame)}"
        )

    for led, (colour, brightness) in enumerate(frame):
        strip.set_rgb(led, colour, brightness=brightness)
    strip.apply()


def _interpolate_frame(start: Frame, end: Frame, progress: float) -> Frame:
    if len(start) != len(end):
        raise ValueError("Transition frames must have equal lengths")
    progress = ease_in_out(progress)

    frames: Frame = []
    for (start_colour, start_brightness), (end_colour, end_brightness) in zip(
        start, end
    ):
        if start_colour == OFF:
            target_brightness = end_brightness
        elif end_colour == OFF:
            target_brightness = start_brightness
        else:
            target_brightness = end_brightness

        transition_start_brightness = (
            end_brightness if start_colour == OFF else start_brightness
        )

        brightness = round(
            transition_start_brightness
            + (target_brightness - transition_start_brightness) * progress
        )
        colour = (
            round(start_colour[0] + (end_colour[0] - start_colour[0]) * progress),
            round(start_colour[1] + (end_colour[1] - start_colour[1]) * progress),
            round(start_colour[2] + (end_colour[2] - start_colour[2]) * progress),
        )
        frames.append((colour, brightness))

    return frames
