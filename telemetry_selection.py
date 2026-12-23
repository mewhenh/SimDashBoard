"""Select RPM sources and prepare SimHub telemetry for the dashboard."""

import time
from math import isfinite


VAR_TIMEOUT: float = 30.0
SHIFT_RATIO: float = 0.95

RPM_KEYS: tuple[str, ...] = ("rpmLINQ", "rpmLegacy")

def read_number(
    snapshot: dict[str, str],
    key: str,
    default: float = 0.0,
) -> float:
    """Read a numerical telemetry value or return the default."""

    try:
        value = float(snapshot[key])
    except (KeyError, ValueError, TypeError):
        return default

    return value if isfinite(value) else default


class RPMSelector:
    """Select RPM based on changes in the telemetry."""

    def __init__(self) -> None:
        self.previous: dict[str, float] = {}
        self.latest_change: float = 0.0
        self.rpm_changed: dict[str, float] = {}

    def get_rpm(self, snapshot: dict[str, str]) -> float:

        # Convert telemetry values to numbers
        values: dict[str, float] = {}

        for key in snapshot:
            values[key] = read_number(snapshot, key, -1.0)

        # Check whether any telemetry value has changed
        if values != self.previous:
            self.latest_change = time.monotonic()

            # Remember when each RPM source last changed
            for key in RPM_KEYS:
                if values.get(key) != self.previous.get(key):
                    self.rpm_changed[key] = self.latest_change

            self.previous = values

        # Select the first available RPM within the timeout
        for key in RPM_KEYS:
            rpm = values.get(key, -1.0)

            if rpm < 0:
                continue

            # Compare with the latest change instead of the current time,
            # so pausing the game does not switch to another RPM source.
            age = self.latest_change - self.rpm_changed[key]

            if age < VAR_TIMEOUT:
                return rpm

        return -1.0


def get_rpm_reference(references: list[float]) -> float:
    """Return the first positive RPM reference."""

    for rpm in references:
        if rpm > 0:
            return rpm

    return -1.0


class TelemetrySelector:
    """Select and convert telemetry values for the LED dashboard."""

    def __init__(self) -> None:
        self.rpm_selector = RPMSelector()

    def read(self, snapshot: dict[str, str]) -> dict:
        """Convert a telemetry snapshot into dashboard values."""

        references = [
            read_number(snapshot, "optimalRpmLINQ"),
            read_number(snapshot, "optimalRpmLegacy"),
            read_number(snapshot, "maxRpmLINQ") * SHIFT_RATIO,
            read_number(snapshot, "maxRpmLegacy") * SHIFT_RATIO,
        ]

        return {
            "rpm": self.rpm_selector.get_rpm(snapshot),
            "rpm_reference": get_rpm_reference(references),

            "tc_active": read_number(snapshot, "tcLINQ") == 1,
            "abs_active": read_number(snapshot, "absLINQ") == 1,

            "green_flag": read_number(snapshot, "greenFlag") == 1,
            "yellow_flag": read_number(snapshot, "yellowFlag") == 1,
            "blue_flag": read_number(snapshot, "blueFlag") == 1,
            "white_flag": read_number(snapshot, "whiteFlag") == 1,

            "speed": read_number(snapshot, "speed"),
            "pit_limiter": read_number(snapshot, "pitLimiter") == 1,
            "pit_limit_speed": read_number(snapshot, "pitLimitSpeed"),
        }