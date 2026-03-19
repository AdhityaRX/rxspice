"""Laplace Transform Engine.

Given a transfer function H(s) as a ratio of polynomials:
    H(s) = (b_m*s^m + ... + b_1*s + b_0) / (a_n*s^n + ... + a_1*s + a_0)

Computes:
- H(j*2*pi*f) for AC analysis at frequency f
- Time-domain impulse response via inverse FFT for transient analysis
- Poles and zeros of the transfer function

Reference: SRD REQ-LIB-010 (Behavioral sources with Laplace)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Sequence
from dataclasses import dataclass


@dataclass
class PoleZeroResult:
    """Poles and zeros of a transfer function."""
    poles: NDArray  # Complex array of poles
    zeros: NDArray  # Complex array of zeros
    gain: float     # DC gain or high-frequency gain


class LaplaceTransferFunction:
    """Transfer function H(s) = N(s)/D(s) represented as polynomial coefficients.

    Coefficients are in descending power order:
        numerator = [b_m, b_{m-1}, ..., b_1, b_0]
        denominator = [a_n, a_{n-1}, ..., a_1, a_0]
    """

    def __init__(
        self,
        numerator: Sequence[float],
        denominator: Sequence[float],
    ):
        """Create transfer function from polynomial coefficients.

        Args:
            numerator: Numerator coefficients [b_m, ..., b_0] (descending power).
            denominator: Denominator coefficients [a_n, ..., a_0] (descending power).
        """
        self.numerator = np.array(numerator, dtype=float)
        self.denominator = np.array(denominator, dtype=float)

        if len(self.denominator) == 0 or np.all(self.denominator == 0):
            raise ValueError("Denominator cannot be zero")

    def evaluate(self, s: complex) -> complex:
        """Evaluate H(s) at a single point in the s-plane.

        Args:
            s: Complex frequency point.

        Returns:
            Complex value H(s).
        """
        num = np.polyval(self.numerator, s)
        den = np.polyval(self.denominator, s)
        if den == 0:
            return complex(np.inf, 0)
        return num / den

    def evaluate_at_frequency(self, f: float) -> complex:
        """Evaluate H(j*2*pi*f) for AC analysis.

        Args:
            f: Frequency in Hz.

        Returns:
            Complex value of H at the given frequency.
        """
        s = 1j * 2.0 * np.pi * f
        return self.evaluate(s)

    def frequency_response(
        self,
        frequencies: NDArray,
    ) -> tuple[NDArray, NDArray]:
        """Compute magnitude (dB) and phase (degrees) over frequency array.

        Args:
            frequencies: Array of frequencies in Hz.

        Returns:
            Tuple of (magnitude_db, phase_deg) arrays.
        """
        s = 1j * 2.0 * np.pi * frequencies
        num_vals = np.polyval(self.numerator, s)
        den_vals = np.polyval(self.denominator, s)

        with np.errstate(divide="ignore", invalid="ignore"):
            h = num_vals / den_vals

        magnitude_db = 20.0 * np.log10(np.abs(h))
        phase_degrees = np.degrees(np.angle(h))

        return magnitude_db, phase_degrees

    def impulse_response(
        self,
        duration: float,
        n_points: int = 4096,
    ) -> tuple[NDArray, NDArray]:
        """Compute time-domain impulse response via inverse FFT.

        Args:
            duration: Time duration in seconds.
            n_points: Number of points (power of 2 recommended).

        Returns:
            Tuple of (time_array, response_array).
        """
        dt = duration / n_points
        fs = 1.0 / dt
        freqs = np.fft.rfftfreq(n_points, d=dt)

        # Evaluate H(jw) at each frequency
        s = 1j * 2.0 * np.pi * freqs
        num_vals = np.polyval(self.numerator, s)
        den_vals = np.polyval(self.denominator, s)

        with np.errstate(divide="ignore", invalid="ignore"):
            h_freq = num_vals / den_vals

        # Replace any inf/nan with 0
        h_freq = np.nan_to_num(h_freq, nan=0.0, posinf=0.0, neginf=0.0)

        # Inverse FFT to get impulse response
        impulse = np.fft.irfft(h_freq, n=n_points)
        impulse *= fs  # Scale by sample rate

        time_array = np.linspace(0, duration, n_points, endpoint=False)
        return time_array, impulse

    def step_response(
        self,
        duration: float,
        n_points: int = 4096,
    ) -> tuple[NDArray, NDArray]:
        """Compute step response by integrating impulse response.

        Args:
            duration: Time duration in seconds.
            n_points: Number of points.

        Returns:
            Tuple of (time_array, step_response_array).
        """
        time_arr, impulse = self.impulse_response(duration, n_points)
        dt = duration / n_points
        step = np.cumsum(impulse) * dt
        return time_arr, step

    def poles_and_zeros(self) -> PoleZeroResult:
        """Extract poles and zeros of the transfer function.

        Returns:
            PoleZeroResult with poles, zeros, and gain.
        """
        zeros = np.roots(self.numerator)
        poles = np.roots(self.denominator)
        gain = self.numerator[0] / self.denominator[0] if self.denominator[0] != 0 else float("inf")

        return PoleZeroResult(poles=poles, zeros=zeros, gain=gain)

    def dc_gain(self) -> float:
        """Compute DC gain H(0) = b_0 / a_0."""
        b0 = self.numerator[-1]
        a0 = self.denominator[-1]
        if a0 == 0:
            return float("inf")
        return float(b0 / a0)

    @classmethod
    def from_poles_zeros(
        cls,
        poles: Sequence[complex],
        zeros: Sequence[complex],
        gain: float = 1.0,
    ) -> LaplaceTransferFunction:
        """Create transfer function from poles, zeros, and gain.

        Args:
            poles: List of pole locations in s-plane.
            zeros: List of zero locations in s-plane.
            gain: Overall gain factor.

        Returns:
            LaplaceTransferFunction instance.
        """
        num = gain * np.real(np.poly(zeros))
        den = np.real(np.poly(poles))
        return cls(num, den)

    def __repr__(self) -> str:
        return f"LaplaceTransferFunction(num={self.numerator.tolist()}, den={self.denominator.tolist()})"
