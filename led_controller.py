"""Control the LED dashboard and handle mode transitions."""

import time
from enum import Enum, auto

import frames
import indicators
from led_strip import HD107SStrip
from telemetry import TelemetryStore
from telemetry_selection import TelemetrySelector
from timing import wait_for_next_frame


TRANSITION_SECONDS: float = 0.75
STATUS_ANIMATION_SECONDS: float = 1.5


class DisplayMode(Enum):
    TELEMETRY = auto()
    WRONG_DATA = auto()
    NO_DATA = auto()
    NO_SERIAL = auto()


STATUS_COLOURS: dict[DisplayMode, frames.Colour] = {
    DisplayMode.WRONG_DATA: indicators.WRONG_DATA_COLOUR,
    DisplayMode.NO_DATA: indicators.NO_DATA_COLOUR,
    DisplayMode.NO_SERIAL: indicators.NO_SERIAL_COLOUR,
}


def get_mode(telemetry: TelemetryStore) -> DisplayMode:
    """Determine the current dashboard mode."""

    if not telemetry.is_serial_connected():
        return DisplayMode.NO_SERIAL

    if telemetry.is_data_arriving():
        return DisplayMode.TELEMETRY

    if telemetry.is_wrong_data_arriving():
        return DisplayMode.WRONG_DATA

    return DisplayMode.NO_DATA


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
    mode_started = time.perf_counter()

    frame_period = 1.0 / fps
    deadline = time.perf_counter() + frame_period

    while True:
        mode = get_mode(telemetry)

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
            mode_started = time.perf_counter()

        if mode == DisplayMode.TELEMETRY:
            values = selector.read(telemetry.snapshot())

            frame = indicators.render_dashboard_frame(
                strip,
                **values,
                pit_state=pit_state,
            )

        else:
            elapsed = time.perf_counter() - mode_started

            frame = indicators.render_status_frame(
                strip,
                STATUS_COLOURS[mode],
                progress=elapsed / STATUS_ANIMATION_SECONDS,
            )

        if transition is not None:
            frame, finished = transition.render(frame)

            if finished:
                transition = None

        frames.apply_frame(strip, frame)

        deadline = wait_for_next_frame(deadline, frame_period)