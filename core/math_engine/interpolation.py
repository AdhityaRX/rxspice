"""PWL (Piecewise Linear) Interpolation.

Given a list of (time, value) pairs, returns interpolated value
at any time t. Used for PWL voltage/current sources.

Reference: SRD source type PWL(t1 v1 t2 v2 ... tn vn)
"""

import numpy as np
from numpy.typing import NDArray
from typing import Sequence, Union


def pwl_interpolate(
    points: Sequence[tuple[float, float]],
    t: Union[float, NDArray],
) -> Union[float, NDArray]:
    """Piecewise linear interpolation.

    Args:
        points: Sorted list of (time, value) pairs.
        t: Time point(s) at which to interpolate.

    Returns:
        Interpolated value(s).

    Edge cases:
        - t before first point: returns first value (hold)
        - t after last point: returns last value (hold)
        - Empty points: raises ValueError
    """
    if len(points) == 0:
        raise ValueError("PWL interpolation requires at least one point")

    if len(points) == 1:
        if isinstance(t, np.ndarray):
            return np.full_like(t, points[0][1], dtype=float)
        return float(points[0][1])

    times = np.array([p[0] for p in points], dtype=float)
    values = np.array([p[1] for p in points], dtype=float)

    return np.interp(t, times, values)


def pwl_interpolate_derivative(
    points: Sequence[tuple[float, float]],
    t: float,
) -> float:
    """Compute the slope (derivative) of PWL at time t.

    Returns the slope of the segment containing t.
    At breakpoints, returns the slope of the segment starting at t.
    """
    if len(points) < 2:
        return 0.0

    times = [p[0] for p in points]
    values = [p[1] for p in points]

    if t <= times[0]:
        return 0.0
    if t >= times[-1]:
        return 0.0

    for i in range(len(times) - 1):
        if times[i] <= t <= times[i + 1]:
            dt = times[i + 1] - times[i]
            if dt == 0:
                return 0.0
            return (values[i + 1] - values[i]) / dt

    return 0.0


def pwl_breakpoints(points: Sequence[tuple[float, float]]) -> list[float]:
    """Return list of breakpoint times for timestep control.

    These are the times where the PWL slope changes, which require
    the transient simulator to hit exactly.
    """
    return [p[0] for p in points]
