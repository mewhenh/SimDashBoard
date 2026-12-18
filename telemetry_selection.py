"""Select RPM sources. The 30-second heuristic intentionally matches the original."""
from telemetry_fallbacks import FallbackGroup, FallbackSource, changes_while_other_changes, positive_number


def estimate_shift_rpm(maximum_rpm):
    return maximum_rpm * 0.95


def read_number(snapshot, key, default=0, convert=int):
    try:
        return convert(snapshot.get(key, default))
    except (ValueError, TypeError, OverflowError):
        return default


class TelemetrySelector:
    """Each controller owns its fallback history. Incoming names match SimHub."""

    def __init__(self):
        self.reference_sources = FallbackGroup([
            FallbackSource("optimalRpmLINQ", works_when=positive_number),
            FallbackSource("optimalRpmLegacy", works_when=positive_number),
            FallbackSource("maxRpmLINQ", modify=estimate_shift_rpm, works_when=positive_number),
            FallbackSource("maxRpmLegacy", modify=estimate_shift_rpm, works_when=positive_number),
        ], default=-1)
        self.rpm_sources = FallbackGroup([
            FallbackSource("rpmLINQ", works_when=changes_while_other_changes(30)),
            FallbackSource("rpmLegacy", works_when=changes_while_other_changes(30)),
        ], default=-1)

    def read(self, snapshot):
        return {
            "rpm": self.rpm_sources.value(snapshot, convert=int),
            "rpm_reference": self.reference_sources.value(snapshot, convert=float),
            "tc_active": read_number(snapshot, "tcLINQ"),
            "abs_active": read_number(snapshot, "absLINQ"),
            "green_flag": read_number(snapshot, "greenFlag") == 1,
            "yellow_flag": read_number(snapshot, "yellowFlag") == 1,
            "blue_flag": read_number(snapshot, "blueFlag") == 1,
            "white_flag": read_number(snapshot, "whiteFlag") == 1,
            "speed": read_number(snapshot, "speed", convert=float),
            "pit_limiter": read_number(snapshot, "pitLimiter") == 1,
            "pit_limit_speed": read_number(snapshot, "pitLimitSpeed"),
        }
