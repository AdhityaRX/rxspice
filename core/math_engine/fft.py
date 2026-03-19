"""FFT Analysis Module.

Wrapper around numpy.fft providing:
- compute_fft with windowing support
- One-sided and two-sided spectra
- Magnitude in dB and phase in degrees

Reference: SRD REQ-ANA-009 (FFT spectral analysis)
Mathematics: X[k] = sum_{n=0}^{N-1} x[n] * exp(-j*2*pi*k*n/N)
"""

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Literal
from dataclasses import dataclass


WINDOW_FUNCTIONS = {
    "rectangular": lambda n: np.ones(n),
    "hann": lambda n: np.hanning(n),
    "blackman": lambda n: np.blackman(n),
    "flattop": lambda n: (
        0.21557895
        - 0.41663158 * np.cos(2 * np.pi * np.arange(n) / (n - 1))
        + 0.277263158 * np.cos(4 * np.pi * np.arange(n) / (n - 1))
        - 0.083578947 * np.cos(6 * np.pi * np.arange(n) / (n - 1))
        + 0.006947368 * np.cos(8 * np.pi * np.arange(n) / (n - 1))
    ),
    "kaiser": lambda n, beta=14: np.kaiser(n, beta),
}


@dataclass
class FFTResult:
    """Result of FFT computation."""
    frequencies: NDArray
    magnitudes_db: NDArray
    phases_deg: NDArray
    magnitudes_linear: NDArray
    spectrum_complex: NDArray


def compute_fft(
    signal: NDArray,
    sample_rate: float,
    window: str = "rectangular",
    sided: Literal["one", "two"] = "one",
    kaiser_beta: float = 14.0,
) -> FFTResult:
    """Compute FFT of a time-domain signal.

    Args:
        signal: Time-domain samples (1D array).
        sample_rate: Sampling rate in Hz.
        window: Window function name.
        sided: "one" for one-sided (positive freq), "two" for two-sided.
        kaiser_beta: Beta parameter for Kaiser window.

    Returns:
        FFTResult with frequencies, magnitudes (dB and linear), phases.
    """
    n = len(signal)

    # Apply window
    if window == "kaiser":
        w = np.kaiser(n, kaiser_beta)
    elif window in WINDOW_FUNCTIONS:
        w = WINDOW_FUNCTIONS[window](n)
    else:
        raise ValueError(f"Unknown window function: {window}. Available: {list(WINDOW_FUNCTIONS.keys())}")

    # Normalize window to preserve amplitude
    w_sum = np.sum(w)
    if w_sum == 0:
        w_sum = 1.0

    windowed = signal * w

    # Compute FFT
    spectrum = np.fft.fft(windowed)
    freqs = np.fft.fftfreq(n, d=1.0 / sample_rate)

    if sided == "one":
        # One-sided: take positive frequencies only
        n_half = n // 2 + 1
        spectrum = spectrum[:n_half]
        freqs = freqs[:n_half]
        # Double the amplitude for one-sided (except DC and Nyquist)
        magnitudes = np.abs(spectrum) * 2.0 / w_sum
        magnitudes[0] /= 2.0  # DC component
        if n % 2 == 0:
            magnitudes[-1] /= 2.0  # Nyquist component
    else:
        magnitudes = np.abs(spectrum) / w_sum

    # Compute dB magnitude
    with np.errstate(divide="ignore"):
        magnitudes_db = 20.0 * np.log10(magnitudes)

    phases_deg = np.degrees(np.angle(spectrum))

    return FFTResult(
        frequencies=freqs,
        magnitudes_db=magnitudes_db,
        phases_deg=phases_deg,
        magnitudes_linear=magnitudes,
        spectrum_complex=spectrum,
    )
