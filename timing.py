"""Schedule frames without replaying missed frames after a delay."""
import time


def wait_for_next_frame(deadline: float, frame_period: float) -> float:
    """Wait for the next future deadline and return the following deadline."""
    
    if frame_period <= 0:
        raise ValueError("Frame period must be positive")
    
    now = time.perf_counter()
    
    # skip missed frames
    if now > deadline:
        missed_frames = int((now - deadline) // frame_period) + 1
        deadline += missed_frames * frame_period
        
    remaining_time = max(0.0, deadline - time.perf_counter())
    time.sleep(remaining_time)
    return deadline + frame_period
