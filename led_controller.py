"""Select LED modes and render at 120 Hz. This does not control the HDMI screen."""
import time
from enum import Enum, auto

import frames
import indicators
from telemetry_selection import TelemetrySelector
from timing import wait_for_next_frame

TRANSITION_SECONDS = 0.75


class DisplayMode(Enum):
    NO_SERIAL = auto()
    NO_DATA = auto()
    TELEMETRY = auto()


def get_mode(serial_connected, data_arriving):
    if not serial_connected:
        return DisplayMode.NO_SERIAL
    if not data_arriving:
        return DisplayMode.NO_DATA
    return DisplayMode.TELEMETRY


def run_display(strip, telemetry, fps=120):
    if fps <= 0:
        raise ValueError("FPS must be positive")
    selector = TelemetrySelector()
    pit_state = indicators.PitLimiterState()
    current_mode = None
    transition = None
    frame_period = 1.0 / fps
    deadline = time.perf_counter() + frame_period

    while True:
        mode = get_mode(telemetry.is_serial_connected(), telemetry.is_data_arriving())
        if mode != current_mode:
            transition = frames.begin_frame_transition(strip, TRANSITION_SECONDS)
            current_mode = mode

        if mode == DisplayMode.NO_SERIAL:
            destination = indicators.render_no_serial_frame(strip)
        elif mode == DisplayMode.NO_DATA:
            destination = indicators.render_no_data_frame(strip)
        else:
            # All indicators use values from the same received packet snapshot.
            values = selector.read(telemetry.snapshot())
            destination = indicators.render_dashboard_frame(strip, **values, pit_state=pit_state)

        if transition is None:
            output = destination
        else:
            output, finished = transition.render(destination)
            if finished:
                transition = None
        frames.apply_frame(strip, output)
        deadline = wait_for_next_frame(deadline, frame_period)
