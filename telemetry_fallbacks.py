"""Reusable ordered fallbacks for telemetry values.

Create ``FallbackSource`` objects, put them in a ``FallbackGroup``, and choose
the first source whose ``works_when`` condition accepts its value. Conditions
are explicit: by default a value is considered valid whenever it is present.
"""

import time


def _present(value, telemetry, state):
    return value is not None


def unchanged(value):
    """Default transformation: keep the selected value as it is."""
    return value


class FallbackSource:
    """One incoming field, its validity rule, and optional transformation."""

    def __init__(self, key, modify=unchanged, works_when=_present, name=None):
        self.key = key
        self.modify = modify
        self.works_when = works_when
        self.name = name


class FallbackGroup:
    """Try sources in order and remember the history of sources examined."""

    def __init__(self, sources, default=None):
        self.sources = sources
        self.default = default
        self._state = {}

    def get(self, telemetry, now=None, convert=None):
        """Return ``(value, source_name)`` for the first working source."""
        now = time.monotonic() if now is None else now
        if convert is None:
            convert = unchanged
        for source in self.sources:
            raw = telemetry.get(source.key)
            state = self._state.setdefault(source.key, {})
            previous = state.get("value")
            state["changed_at"] = now if raw != previous else state.get("changed_at", now)
            state["previous"] = previous
            state["value"] = raw
            state["now"] = now
            state["key"] = source.key
            try:
                converted = convert(raw) if raw is not None else None
                if not source.works_when(converted, telemetry, state):
                    continue
                value = source.modify(converted)
                return value, source.name or source.key
            except (TypeError, ValueError, ArithmeticError):
                continue
        return self.default, None

    def value(self, telemetry, now=None, convert=None):
        """Return only the selected value."""
        return self.get(telemetry, now, convert=convert)[0]


def positive_number(value, telemetry, state):
    """only accept positive numeric values."""
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def changes_while_other_changes(timeout_seconds, epsilon=0.5):
    """Reject a stuck value while any other telemetry field continues moving.

    The source being checked is excluded. A value may remain constant
    indefinitely if the rest of the telemetry is also constant. Each source
    keeps its own snapshot of the other fields between calls.

    SimHub can repeatedly transmit an old game's RPM, so packet freshness
    alone is insufficient. This is a heuristic, not proof of source validity.
    Other-field activity must have occurred within the last two seconds;
    it does not need to have continued throughout the entire timeout.
    A lower-priority source is only examined if earlier sources fail.
    """

    def check(value, telemetry, state):
        if value is None:
            return False
        now = state["now"]

        source_key = state["key"]
        source_state = state.setdefault(
            "_changes_while_other_changes",
            {"previous_telemetry": None, "activity_changed_at": None},
        )
        previous_telemetry = source_state.get("previous_telemetry")
        activity_changed_at = source_state.get("activity_changed_at")

        other_fields = {
            key: other_value
            for key, other_value in telemetry.items()
            if key != source_key
        }
        if previous_telemetry is not None and any(
            _values_differ(previous_telemetry.get(key), other_value, epsilon)
            for key, other_value in other_fields.items()
        ):
            activity_changed_at = now
        source_state["previous_telemetry"] = other_fields
        source_state["activity_changed_at"] = activity_changed_at

        source_age = now - state.get("changed_at", now)
        activity_is_moving = (
            activity_changed_at is not None and now - activity_changed_at <= 2.0
        )
        return not (activity_is_moving and source_age >= timeout_seconds)

    return check


def _values_differ(previous, current, epsilon):
    if previous is None or current is None:
        return previous != current
    try:
        return abs(float(current) - float(previous)) > epsilon
    except (TypeError, ValueError):
        return current != previous
