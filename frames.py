"""Build LED frames, combine priorities, and interpolate mode transitions."""
#postpone type annotation evaluation
from __future__ import annotations

import time
from typing import TYPE_CHECKING

# type checker can see the class, without importing it
if TYPE_CHECKING:
    from led_strip import HD107SStrip

from animation_math import clamp, ease_in_out, lerp
from collections.abc import Iterable

Colour = tuple[int, int, int]
Frame = list[tuple[Colour, int]]
OFF: Colour = (0, 0, 0)

class LayeredFrame:
    """A per-LED frame where higher-priority layers win.

    A layer can turn an LED off by using ``OFF`` and brightness ``0``
    it lets a flag or warning suppress a lower-priority indicator.
    """

    def __init__(self, strip: HD107SStrip) -> None:
        self.strip = strip
        self._colours = [OFF] * strip.led_count
        self._brightness = [0] * strip.led_count
        self._priorities = [-1] * strip.led_count

    def set_led(self,
        index: int,
        colour: Colour,
        brightness: int,
        priority: int,
    ) -> None:
        """Set a single LED to the given colour, brightness, and priority."""
        if not 0 <= index < self.strip.led_count:
            raise IndexError(f"Invalid LED index: {index}")
        
        # Equal priority: the later drawing operation wins.
        if priority >= self._priorities[index]:
            self._colours[index] = colour
            self._brightness[index] = brightness
            self._priorities[index] = priority

    def set_range(
        self,
        leds: Iterable[int],
        colour: tuple[int, int, int],
        brightness: int,
        priority: int,
    ) -> None:
        """Set a range of LEDs to the same colour, brightness, and priority."""
        for led in leds:
            self.set_led(led, colour, brightness, priority)

    def to_frame(self) -> Frame:
        """Return this rendered frame without sending it to the strip."""
        # zip all the colours and brightness together into a list of tuples
        return list(zip(self._colours, self._brightness))


def capture_frame(strip: HD107SStrip) -> Frame:
    """Snapshot the exact frame currently buffered on the LED strip."""
    # convert the list of (red, green, blue, brightness) tuples into a list of ((red, green, blue), brightness) tuples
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

    def __init__(self, source: Frame, started_at: float, duration: float) -> None:
        self.source = source
        self.started_at = started_at
        self.duration = duration

    def render(
        self,
        destination: Frame,
        now: float | None = None
    ) -> tuple[Frame, bool]:
        """interpolate between the source and destination frames, returning a new frame and whether the transition is finished."""
        if now is None:
            now = time.perf_counter()

        if self.duration <= 0:
            return destination, True

        progress = clamp((now - self.started_at) / self.duration, 0.0, 1.0)

        frame = _interpolate_frame(self.source, destination, progress)
        return frame, progress >= 1.0


def begin_frame_transition(
    strip: HD107SStrip,
    duration: float,
) -> FrameTransition | None:
    """Capture the currently buffered frame without blocking the update loop."""
    if duration <= 0:
        return None

    return FrameTransition(
        source=capture_frame(strip),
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
    """helper function to interpolate between two frames, returning a new frame"""
    if len(start) != len(end):
        raise ValueError("Transition frames must have equal lengths")
    
    if progress >= 1.0:
        return end.copy()

    progress = ease_in_out(progress)
    result: Frame = []

    for (start_colour, start_brightness), (end_colour, end_brightness) in zip(
        start, end
    ):
        # Avoid dimming the LED twice when fading to or from black.
        if start_colour == OFF:
            start_brightness = end_brightness
        elif end_colour == OFF:
            end_brightness = start_brightness

        brightness = round(lerp(start_brightness, end_brightness, progress))

        colour: Colour = (
            round(lerp(start_colour[0], end_colour[0], progress)),
            round(lerp(start_colour[1], end_colour[1], progress)),
            round(lerp(start_colour[2], end_colour[2], progress)),
        )

        result.append((colour, brightness))

    return result