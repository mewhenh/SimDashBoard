"""Schedule frames without replaying missed frames after a delay."""
import time


def wait_for_next_frame(deadline, frame_period):
    """Wait for the next future deadline and return the following deadline."""
    if frame_period <= 0:
        raise ValueError("Frame period must be positive")
    now = time.perf_counter()
    if now > deadline:
        missed = int((now - deadline) // frame_period) + 1
        deadline += missed * frame_period
    time.sleep(max(0.0, deadline - time.perf_counter()))
    return deadline + frame_period
