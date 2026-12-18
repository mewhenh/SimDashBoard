"""Small calculations shared by animations. Progress normally ranges from 0 to 1."""

def ease_in_out(progress: float) -> float:
    """Map progress from 0..1 to smoothly eased progress from 0..1."""
    progress = max(0.0, min(1.0, progress))
    return progress * progress * (3.0 - 2.0 * progress)


def ease_in_bounce(progress: float, bounce_count: int, first_phase_factor: float, first_phase_fraction: float) -> float:
    """Ease from 0 to 1 * factor during the first phase, then bounce around 1."""
    progress = max(0.0, min(1.0, progress))
    first_phase_fraction = max(0.0, min(1.0, first_phase_fraction))
    bounce_count = max(1, int(bounce_count))

    if progress <= first_phase_fraction:
        if first_phase_fraction == 0.0:
            return first_phase_factor
        return ease_in_out(progress / first_phase_fraction) * first_phase_factor

    if first_phase_fraction == 1.0:
        return ease_in_out(progress) * first_phase_factor

    if bounce_count == 1:
        return first_phase_factor + ease_in_out((progress - first_phase_fraction) / (1.0 - first_phase_fraction)) * (1.0 - first_phase_factor)

    bounce_width = (1.0 - first_phase_fraction) / bounce_count
    bounce_index = min(int((progress - first_phase_fraction) / bounce_width), bounce_count - 1)
    bounce_start_t = first_phase_fraction + bounce_index * bounce_width
    local_progress = max(0.0, min(1.0, (progress - bounce_start_t) / bounce_width))
    initial_amplitude = abs(first_phase_factor - 1.0)
    start_bounce_number = bounce_index + 1
    start_amplitude = initial_amplitude * ((bounce_count - bounce_index) / bounce_count)
    start_value = (
        1.0 + start_amplitude
        if start_bounce_number % 2 == 1
        else 1.0 - start_amplitude
    )

    if bounce_index == bounce_count - 1:
        end_value = 1.0
    else:
        end_bounce_number = start_bounce_number + 1
        end_amplitude = initial_amplitude * ((bounce_count - bounce_index - 1) / bounce_count)
        end_value = (
            1.0 + end_amplitude
            if end_bounce_number % 2 == 1
            else 1.0 - end_amplitude
        )

    eased_progress = ease_in_out(local_progress)
    return start_value + eased_progress * (end_value - start_value)


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))
