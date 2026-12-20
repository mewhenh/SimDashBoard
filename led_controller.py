"""Control the LED dashboard and handle mode transitions."""

from __future__ import annotations

import time
from enum import Enum, auto
from typing import TYPE_CHECKING

import frames
import indicators
from telemetry_selection import TelemetrySelector
from timing import wait_for_next_frame

if TYPE_CHECKING:
    from led_strip import HD107SStrip
    from telemetry import TelemetryStore


TRANSITION_SECONDS: float = 0.75


class DisplayMode(Enum):
    NO_SERIAL = auto()
    NO_DATA = auto()
    TELEMETRY = auto()


def get_mode(serial_connected: bool, data_arriving: bool) -> DisplayMode:
    """Determine the current dashboard mode."""

    if not serial_connected:
        return DisplayMode.NO_SERIAL

    if not data_arriving:
        return DisplayMode.NO_DATA

    return DisplayMode.TELEMETRY


def run_display(
    strip: HD107SStrip,
    telemetry: TelemetryStore,
    fps: int = 120,
) -> None:
    """Continuously render the LED dashboard at the target refresh rate."""

    if fps <= 0:
        raise ValueError("FPS must be positive")

    # Preserve RPM history and pit limiter state between frames.
    selector = TelemetrySelector()
    pit_state = indicators.PitLimiterState()

    previous_mode: DisplayMode | None = None
    transition: frames.FrameTransition | None = None

    frame_period = 1.0 / fps
    deadline = time.perf_counter() + frame_period

    while True:
        mode = get_mode(
            telemetry.is_serial_connected(),
            telemetry.is_data_arriving(),
        )

        # Start a new transition whenever the display mode changes
        if mode != previous_mode:

            # Reset telemetry history when the connection is lost
            if previous_mode == DisplayMode.TELEMETRY:
                selector = TelemetrySelector()
                pit_state = indicators.PitLimiterState()

            transition = frames.begin_frame_transition(
                strip,
                TRANSITION_SECONDS,
            )

            previous_mode = mode

        if mode == DisplayMode.NO_SERIAL:
            frame = indicators.render_no_serial_frame(strip)

        elif mode == DisplayMode.NO_DATA:
            frame = indicators.render_no_data_frame(strip)

        else:
            values = selector.read(telemetry.snapshot())

            frame = indicators.render_dashboard_frame(
                strip,
                **values,
                pit_state=pit_state,
            )

        if transition is not None:
            frame, finished = transition.render(frame)

            if finished:
                transition = None

        frames.apply_frame(strip, frame)

        deadline = wait_for_next_frame(deadline, frame_period)