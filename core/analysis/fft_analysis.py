"""FFT Analysis Module.

Fourier analysis on transient simulation results using the core FFT engine.
Provides THD computation, harmonic extraction, and spectral analysis.

Reference: SRD REQ-ANA-009 (FFT spectral analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass
from typing import Optional

from core.math_engine.fft import compute_fft, FFTResult


@dataclass
class FFTAnalysisResult:
    """Extended FFT analysis result with harmonics and THD."""
    fft_result: FFTResult
    fundamental_freq: float        # Detected fundamental frequency (Hz)
    fundamental_magnitude: float   # Magnitude of fundamental
    harmonics: list[dict]          # List of {order, freq, magnitude, magnitude_db, phase_deg}
    thd_percent: float             # Total Harmonic Distortion (%)
    thd_plus_noise_percent: float  # THD+N (%)
    snr_db: float                  # Signal-to-noise ratio (dB)
    dc_offset: float               # DC component magnitude


def analyze_transient_fft(
    time: NDArray,
    signal: NDArray,
    fundamental: Optional[float] = None,
    n_harmonics: int = 10,
    window: str = "hann",
) -> FFTAnalysisResult:
    """Perform FFT analysis on a transient simulation waveform.

    Args:
        time: Time array from transient simulation (seconds).
        signal: Signal array (voltage or current).
        fundamental: Expected fundamental frequency in Hz. If None, auto-detect.
        n_harmonics: Number of harmonics to extract.
        window: Window function for FFT.

    Returns:
        FFTAnalysisResult with harmonics and distortion metrics.
    """
    n = len(signal)
    if n < 2:
        raise ValueError("Signal must have at least 2 samples")

    # Determine sample rate from time array
    dt = (time[-1] - time[0]) / (n - 1)
    sample_rate = 1.0 / dt

    # Compute FFT
    fft_result = compute_fft(signal, sample_rate, window=window, sided="one")

    freqs = fft_result.frequencies
    mags = fft_result.magnitudes_linear

    # DC offset
    dc_offset = float(mags[0])

    # Auto-detect fundamental: largest peak above DC
    if fundamental is None:
        # Skip DC bin (index 0) and find peak
        search_mags = mags[1:]
        peak_idx = np.argmax(search_mags) + 1
        fundamental = float(freqs[peak_idx])
    else:
        # Find closest bin to expected fundamental
        peak_idx = int(np.argmin(np.abs(freqs - fundamental)))

    if fundamental <= 0:
        fundamental = float(freqs[1]) if len(freqs) > 1 else 1.0

    fundamental_magnitude = float(mags[peak_idx])

    # Extract harmonics
    harmonics = []
    freq_resolution = sample_rate / n

    for h in range(1, n_harmonics + 1):
        h_freq = h * fundamental
        if h_freq >= sample_rate / 2:
            break
        h_idx = int(np.argmin(np.abs(freqs - h_freq)))
        h_mag = float(mags[h_idx])
        h_mag_db = float(fft_result.magnitudes_db[h_idx])
        h_phase = float(fft_result.phases_deg[h_idx])

        harmonics.append({
            "order": h,
            "freq": float(freqs[h_idx]),
            "magnitude": h_mag,
            "magnitude_db": h_mag_db,
            "phase_deg": h_phase,
        })

    # Compute THD = sqrt(sum(V_h^2 for h>=2)) / V_1
    if fundamental_magnitude > 0 and len(harmonics) > 1:
        harmonic_power = sum(h["magnitude"] ** 2 for h in harmonics[1:])
        thd_percent = 100.0 * np.sqrt(harmonic_power) / fundamental_magnitude
    else:
        thd_percent = 0.0

    # THD+N = sqrt(total_power - fundamental_power - DC_power) / fundamental
    total_power = np.sum(mags[1:] ** 2)  # Exclude DC
    fund_power = fundamental_magnitude ** 2
    noise_plus_harmonics = max(total_power - fund_power, 0.0)
    thd_n_percent = (
        100.0 * np.sqrt(noise_plus_harmonics) / fundamental_magnitude
        if fundamental_magnitude > 0
        else 0.0
    )

    # SNR
    noise_power = max(total_power - fund_power - sum(h["magnitude"] ** 2 for h in harmonics[1:]), 1e-30)
    snr_db = 10.0 * np.log10(fund_power / noise_power) if fund_power > 0 else 0.0

    return FFTAnalysisResult(
        fft_result=fft_result,
        fundamental_freq=fundamental,
        fundamental_magnitude=fundamental_magnitude,
        harmonics=harmonics,
        thd_percent=thd_percent,
        thd_plus_noise_percent=thd_n_percent,
        snr_db=snr_db,
        dc_offset=dc_offset,
    )
