"""Complex Number Utilities for AC Analysis.

Provides conversion between rectangular and polar forms,
magnitude in dB, and phase in degrees.

Reference: SRD REQ-ANA-002 (AC analysis frequency response)
"""

import numpy as np
from numpy.typing import NDArray
from typing import Union

ComplexLike = Union[complex, float, NDArray]


def magnitude_db(z: ComplexLike) -> Union[float, NDArray]:
    """Compute magnitude in decibels: 20 * log10(|z|).

    Args:
        z: Complex number or array.

    Returns:
        Magnitude in dB. Returns -inf for zero input.
    """
    mag = np.abs(z)
    with np.errstate(divide="ignore"):
        return 20.0 * np.log10(mag)


def phase_deg(z: ComplexLike) -> Union[float, NDArray]:
    """Compute phase angle in degrees using atan2(imag, real).

    Args:
        z: Complex number or array.

    Returns:
        Phase in degrees, range [-180, 180].
    """
    return np.degrees(np.angle(z))


def polar_to_rect(magnitude: Union[float, NDArray], phase_degrees: Union[float, NDArray]) -> ComplexLike:
    """Convert polar (magnitude, phase_degrees) to rectangular complex.

    Args:
        magnitude: Absolute magnitude (not dB).
        phase_degrees: Phase angle in degrees.

    Returns:
        Complex number in rectangular form.
    """
    phase_rad = np.radians(phase_degrees)
    return magnitude * (np.cos(phase_rad) + 1j * np.sin(phase_rad))


def rect_to_polar(z: ComplexLike) -> tuple:
    """Convert rectangular complex to polar (magnitude, phase_degrees).

    Args:
        z: Complex number or array.

    Returns:
        Tuple of (magnitude, phase_degrees).
    """
    return np.abs(z), phase_deg(z)
