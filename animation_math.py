"""Small calculations shared by animations. Progress normally ranges from 0 to 1."""

from typing import TypeVar

T = TypeVar("T", int, float)

def clamp(value: T, minimum: T, maximum: T) -> T:
    return max(minimum, min(maximum, value))

def lerp(start: float, end: float, progress: float) -> float:
    """Linearly interpolate between two values."""
    return start + (end - start) * progress

def ease_in_out(progress: float) -> float:
    """Map progress from 0..1 to smoothly eased progress from 0..1."""
    progress = max(0.0, min(1.0, progress))
    # 3x^2 - 2x^3
    return progress * progress * (3.0 - 2.0 * progress)


def ease_in_bounce(progress: float, bounce_count: int, initial_target: float, initial_duration_fraction: float) -> float:
    """Ease from 0 to 1 * factor during the first phase, then bounce around 1."""
    progress = clamp(progress, 0.0, 1.0)
    initial_duration_fraction = clamp(initial_duration_fraction, 0.0, 1.0)
    bounce_count = max(1, int(bounce_count))

    # If the progress is in the initial phase, ease from 0 to the initial target.
    if progress <= initial_duration_fraction:
        if initial_duration_fraction == 0.0:
            return initial_target
        return ease_in_out(progress / initial_duration_fraction) * initial_target

    # divide the remaining progress into equal segments for each bounce
    bounce_duration = (1.0 - initial_duration_fraction) / bounce_count

    # which bounce are we in? (0-indexed)
    bounce_index = min(
        int((progress - initial_duration_fraction) / bounce_duration),
        bounce_count - 1
    )

    # calculate the start time of this bounce in the overall progress range
    bounce_start_time = initial_duration_fraction + bounce_index * bounce_duration

    # calculate the local progress within this bounce (0 to 1)
    local_progress = clamp(
        (progress - bounce_start_time) / bounce_duration, 0.0, 1.0
    )

    def bounce_value(index: int) -> float:
        """Calculate the end amplitude of the given bounce index"""

        # Reduce amplitude linearly with each bounce
        amplitude = (initial_target - 1.0) * (
            (bounce_count - index) / bounce_count
        )

        # Alternate between overshooting and undershooting
        if index % 2 == 0:
            return 1.0 + amplitude

        return 1.0 - amplitude

    start_value = bounce_value(bounce_index)
    end_value = bounce_value(bounce_index + 1)

    # Calculate eased progress for the current bounce
    eased_progress = ease_in_out(local_progress)
    return start_value + eased_progress * (end_value - start_value)