"""Frequency Response Analysis (FRA) for SMPS Control Loops.

Injects small sinusoidal perturbations at a test point during transient
simulation and measures the response to compute loop gain T(f).
Extracts gain margin and phase margin from the Bode plot.

Reference: SRD REQ-ANA-012 (Frequency response analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass
from typing import Optional, Callable


@dataclass
class FRAResult:
    """Result of Frequency Response Analysis."""
    frequencies: NDArray        # Hz
    gain_db: NDArray            # Loop gain magnitude in dB
    phase_deg: NDArray          # Loop gain phase in degrees
    gain_margin_db: float       # Gain margin in dB (positive = stable)
    phase_margin_deg: float     # Phase margin in degrees (positive = stable)
    crossover_freq: float       # Unity gain (0 dB) crossover frequency in Hz
    phase_crossover_freq: float # -180 deg crossover frequency in Hz
    loop_gain_complex: NDArray  # Complex T(f) values


def inject_and_measure(
    sim_func: Callable[[NDArray, float], NDArray],
    frequencies: NDArray,
    amplitude: float = 0.01,
    n_cycles: int = 8,
    sample_rate_multiplier: int = 64,
) -> FRAResult:
    """Run FRA by injecting perturbations and measuring response.

    For each frequency, injects a sinusoidal perturbation into the loop
    and measures the resulting response at the measurement point.

    Args:
        sim_func: Callable(time_array, inject_frequency) -> response_array.
            Simulates the circuit with a sinusoidal injection at the given
            frequency and returns the time-domain response signal.
        frequencies: Array of test frequencies in Hz.
        amplitude: Injection amplitude (fraction of DC, e.g., 0.01 = 1%).
        n_cycles: Number of sine cycles per frequency point.
        sample_rate_multiplier: Samples per cycle (Nyquist margin).

    Returns:
        FRAResult with Bode data and stability margins.
    """
    n_freq = len(frequencies)
    gain_complex = np.zeros(n_freq, dtype=complex)

    for i, freq in enumerate(frequencies):
        period = 1.0 / freq
        duration = n_cycles * period
        n_samples = int(n_cycles * sample_rate_multiplier)
        dt = duration / n_samples
        t = np.linspace(0, duration, n_samples, endpoint=False)

        # Injection signal
        injection = amplitude * np.sin(2.0 * np.pi * freq * t)

        # Get response from simulator
        response = sim_func(t, freq)

        # Use last n_cycles/2 to avoid transient startup
        settle_samples = n_samples // 2
        t_meas = t[settle_samples:]
        resp_meas = response[settle_samples:]
        inj_meas = injection[settle_samples:]

        # Extract fundamental using correlation (lock-in detection)
        sin_ref = np.sin(2.0 * np.pi * freq * t_meas)
        cos_ref = np.cos(2.0 * np.pi * freq * t_meas)
        n_meas = len(t_meas)

        # Response phasor
        resp_sin = 2.0 * np.mean(resp_meas * sin_ref)
        resp_cos = 2.0 * np.mean(resp_meas * cos_ref)
        resp_phasor = complex(resp_cos, resp_sin)

        # Injection phasor
        inj_sin = 2.0 * np.mean(inj_meas * sin_ref)
        inj_cos = 2.0 * np.mean(inj_meas * cos_ref)
        inj_phasor = complex(inj_cos, inj_sin)

        # Loop gain = response / injection
        if abs(inj_phasor) > 1e-30:
            gain_complex[i] = resp_phasor / inj_phasor
        else:
            gain_complex[i] = complex(0, 0)

    gain_db = 20.0 * np.log10(np.maximum(np.abs(gain_complex), 1e-30))
    phase_deg = np.degrees(np.angle(gain_complex))

    # Unwrap phase for margin computation
    phase_unwrapped = np.unwrap(np.radians(phase_deg))
    phase_deg_unwrapped = np.degrees(phase_unwrapped)

    # Find gain crossover (0 dB crossing)
    crossover_freq, phase_margin = _find_gain_crossover(
        frequencies, gain_db, phase_deg_unwrapped
    )

    # Find phase crossover (-180 deg crossing)
    phase_crossover_freq, gain_margin = _find_phase_crossover(
        frequencies, gain_db, phase_deg_unwrapped
    )

    return FRAResult(
        frequencies=frequencies,
        gain_db=gain_db,
        phase_deg=phase_deg,
        gain_margin_db=gain_margin,
        phase_margin_deg=phase_margin,
        crossover_freq=crossover_freq,
        phase_crossover_freq=phase_crossover_freq,
        loop_gain_complex=gain_complex,
    )


def compute_fra_from_transfer_function(
    frequencies: NDArray,
    transfer_func: Callable[[complex], complex],
) -> FRAResult:
    """Compute FRA directly from a transfer function H(s).

    Useful for analytical loop gain evaluation without transient simulation.

    Args:
        frequencies: Array of frequencies in Hz.
        transfer_func: Callable that takes complex s and returns H(s).

    Returns:
        FRAResult with Bode data and stability margins.
    """
    n_freq = len(frequencies)
    gain_complex = np.zeros(n_freq, dtype=complex)

    for i, f in enumerate(frequencies):
        s = 1j * 2.0 * np.pi * f
        gain_complex[i] = transfer_func(s)

    gain_db = 20.0 * np.log10(np.maximum(np.abs(gain_complex), 1e-30))
    phase_deg = np.degrees(np.angle(gain_complex))

    phase_unwrapped = np.unwrap(np.radians(phase_deg))
    phase_deg_unwrapped = np.degrees(phase_unwrapped)

    crossover_freq, phase_margin = _find_gain_crossover(
        frequencies, gain_db, phase_deg_unwrapped
    )
    phase_crossover_freq, gain_margin = _find_phase_crossover(
        frequencies, gain_db, phase_deg_unwrapped
    )

    return FRAResult(
        frequencies=frequencies,
        gain_db=gain_db,
        phase_deg=phase_deg,
        gain_margin_db=gain_margin,
        phase_margin_deg=phase_margin,
        crossover_freq=crossover_freq,
        phase_crossover_freq=phase_crossover_freq,
        loop_gain_complex=gain_complex,
    )


def _find_gain_crossover(
    frequencies: NDArray,
    gain_db: NDArray,
    phase_deg: NDArray,
) -> tuple[float, float]:
    """Find 0 dB crossover frequency and phase margin.

    Phase margin = 180 + phase(at 0 dB crossover).

    Returns:
        (crossover_frequency_hz, phase_margin_degrees)
    """
    crossover_freq = 0.0
    phase_margin = float("inf")

    for i in range(len(gain_db) - 1):
        if gain_db[i] >= 0 and gain_db[i + 1] < 0:
            # Interpolate to find exact 0 dB crossing
            frac = gain_db[i] / (gain_db[i] - gain_db[i + 1])
            crossover_freq = frequencies[i] + frac * (frequencies[i + 1] - frequencies[i])
            phase_at_cross = phase_deg[i] + frac * (phase_deg[i + 1] - phase_deg[i])
            phase_margin = 180.0 + phase_at_cross
            break

    return crossover_freq, phase_margin


def _find_phase_crossover(
    frequencies: NDArray,
    gain_db: NDArray,
    phase_deg: NDArray,
) -> tuple[float, float]:
    """Find -180 deg crossover frequency and gain margin.

    Gain margin = -gain_db(at -180 deg crossing).

    Returns:
        (phase_crossover_frequency_hz, gain_margin_db)
    """
    phase_crossover_freq = 0.0
    gain_margin = float("inf")

    for i in range(len(phase_deg) - 1):
        if phase_deg[i] >= -180 and phase_deg[i + 1] < -180:
            frac = (phase_deg[i] + 180.0) / (phase_deg[i] - phase_deg[i + 1])
            phase_crossover_freq = frequencies[i] + frac * (frequencies[i + 1] - frequencies[i])
            gain_at_cross = gain_db[i] + frac * (gain_db[i + 1] - gain_db[i])
            gain_margin = -gain_at_cross
            break

    return phase_crossover_freq, gain_margin
