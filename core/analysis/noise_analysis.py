"""Noise Analysis Module.

Computes noise spectral density at circuit output:
- Thermal noise: i^2 = 4kT/R per Hz for each resistor
- Shot noise: i^2 = 2qI per Hz for each PN junction
- Flicker noise: i^2 = Kf*I^Af/f per Hz
- Sums all contributions referred to output and input

Reference: SRD REQ-ANA-011 (Noise analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass
from typing import Optional, Sequence

# Physical constants
K_BOLTZMANN = 1.380649e-23   # J/K
Q_ELECTRON = 1.602176634e-19  # C


@dataclass
class NoiseSource:
    """A single noise contribution."""
    name: str
    noise_type: str  # "thermal", "shot", "flicker"
    spectral_density: NDArray  # V^2/Hz or A^2/Hz over frequency
    referred_to: str = "output"  # "output" or "input"


@dataclass
class NoiseResult:
    """Result of noise analysis."""
    frequencies: NDArray
    onoise_density: NDArray   # V/sqrt(Hz) — output-referred noise voltage density
    inoise_density: NDArray   # V/sqrt(Hz) — input-referred noise voltage density
    total_onoise_squared: NDArray  # V^2/Hz total at output
    total_inoise_squared: NDArray  # V^2/Hz total at input
    sources: list[NoiseSource]
    integrated_onoise: float  # RMS noise voltage (V) integrated over bandwidth
    integrated_inoise: float  # RMS noise voltage (V) integrated over bandwidth


def thermal_noise_current_density(resistance: float, temperature_k: float = 300.15) -> float:
    """Compute thermal noise current spectral density for a resistor.

    i^2 = 4kT/R  (A^2/Hz, white noise — frequency independent)

    Args:
        resistance: Resistance in Ohms.
        temperature_k: Temperature in Kelvin.

    Returns:
        Current noise spectral density in A^2/Hz.
    """
    if resistance <= 0:
        return 0.0
    return 4.0 * K_BOLTZMANN * temperature_k / resistance


def thermal_noise_voltage_density(resistance: float, temperature_k: float = 300.15) -> float:
    """Compute thermal noise voltage spectral density for a resistor.

    v^2 = 4kTR  (V^2/Hz, white noise)

    Args:
        resistance: Resistance in Ohms.
        temperature_k: Temperature in Kelvin.

    Returns:
        Voltage noise spectral density in V^2/Hz.
    """
    if resistance <= 0:
        return 0.0
    return 4.0 * K_BOLTZMANN * temperature_k * resistance


def shot_noise_density(dc_current: float) -> float:
    """Compute shot noise current spectral density for a PN junction.

    i^2 = 2qI  (A^2/Hz, white noise)

    Args:
        dc_current: DC bias current through the junction in Amps.

    Returns:
        Current noise spectral density in A^2/Hz.
    """
    return 2.0 * Q_ELECTRON * abs(dc_current)


def flicker_noise_density(
    dc_current: float,
    frequency: float,
    kf: float = 1e-25,
    af: float = 1.0,
) -> float:
    """Compute flicker (1/f) noise current spectral density.

    i^2 = Kf * I^Af / f  (A^2/Hz)

    Args:
        dc_current: DC bias current in Amps.
        frequency: Frequency in Hz (must be > 0).
        kf: Flicker noise coefficient.
        af: Flicker noise exponent.

    Returns:
        Current noise spectral density in A^2/Hz.
    """
    if frequency <= 0:
        return 0.0
    return kf * abs(dc_current) ** af / frequency


def compute_noise_analysis(
    frequencies: NDArray,
    resistors: Optional[list[dict]] = None,
    junctions: Optional[list[dict]] = None,
    gain: float = 1.0,
    temperature_k: float = 300.15,
) -> NoiseResult:
    """Perform noise analysis across a frequency range.

    Computes all noise contributions and sums them referred to output.
    Input-referred noise is output noise divided by gain.

    Args:
        frequencies: Array of frequencies in Hz.
        resistors: List of dicts with keys: 'name', 'resistance', optional 'gain_to_output'.
            gain_to_output is the transfer function magnitude from the resistor
            noise source to the output (default 1.0).
        junctions: List of dicts with keys: 'name', 'dc_current', optional 'kf', 'af',
            'gain_to_output' (transconductance * Zout or similar).
        gain: Circuit voltage gain from input to output (for input-referred noise).
        temperature_k: Circuit temperature in Kelvin.

    Returns:
        NoiseResult with output and input referred noise spectral densities.
    """
    resistors = resistors or []
    junctions = junctions or []
    n_freq = len(frequencies)

    total_onoise_sq = np.zeros(n_freq)
    sources = []

    # Thermal noise from resistors
    for r_info in resistors:
        name = r_info["name"]
        resistance = r_info["resistance"]
        g2out = r_info.get("gain_to_output", 1.0)

        # Thermal noise voltage: v^2 = 4kTR (V^2/Hz)
        v2_hz = thermal_noise_voltage_density(resistance, temperature_k)
        # Referred to output: multiply by |gain_to_output|^2
        spectral = np.full(n_freq, v2_hz * g2out ** 2)

        total_onoise_sq += spectral
        sources.append(NoiseSource(
            name=name,
            noise_type="thermal",
            spectral_density=spectral,
        ))

    # Shot + flicker noise from PN junctions
    for j_info in junctions:
        name = j_info["name"]
        idc = j_info["dc_current"]
        kf = j_info.get("kf", 0.0)
        af = j_info.get("af", 1.0)
        g2out = j_info.get("gain_to_output", 1.0)
        # Transimpedance from current noise to output voltage
        z_trans = j_info.get("transimpedance", 1.0)

        # Shot noise (white)
        i2_shot = shot_noise_density(idc)
        shot_spectral = np.full(n_freq, i2_shot * z_trans ** 2 * g2out ** 2)

        total_onoise_sq += shot_spectral
        sources.append(NoiseSource(
            name=f"{name}_shot",
            noise_type="shot",
            spectral_density=shot_spectral,
        ))

        # Flicker noise (1/f)
        if kf > 0:
            flicker_spectral = np.array([
                flicker_noise_density(idc, f, kf, af) * z_trans ** 2 * g2out ** 2
                for f in frequencies
            ])
            total_onoise_sq += flicker_spectral
            sources.append(NoiseSource(
                name=f"{name}_flicker",
                noise_type="flicker",
                spectral_density=flicker_spectral,
            ))

    # Input-referred noise
    gain_sq = gain ** 2 if gain != 0 else 1.0
    total_inoise_sq = total_onoise_sq / gain_sq

    # Compute voltage densities (V/sqrt(Hz))
    onoise_density = np.sqrt(total_onoise_sq)
    inoise_density = np.sqrt(total_inoise_sq)

    # Integrate noise over bandwidth (trapezoidal)
    if len(frequencies) > 1:
        integrated_onoise_sq = np.trapz(total_onoise_sq, frequencies)
        integrated_inoise_sq = np.trapz(total_inoise_sq, frequencies)
    else:
        integrated_onoise_sq = 0.0
        integrated_inoise_sq = 0.0

    integrated_onoise = np.sqrt(max(integrated_onoise_sq, 0.0))
    integrated_inoise = np.sqrt(max(integrated_inoise_sq, 0.0))

    return NoiseResult(
        frequencies=frequencies,
        onoise_density=onoise_density,
        inoise_density=inoise_density,
        total_onoise_squared=total_onoise_sq,
        total_inoise_squared=total_inoise_sq,
        sources=sources,
        integrated_onoise=float(integrated_onoise),
        integrated_inoise=float(integrated_inoise),
    )


def noise_bandwidth(frequencies: NDArray, transfer_mag_squared: NDArray) -> float:
    """Compute equivalent noise bandwidth of a filter.

    NBW = integral(|H(f)|^2 df) / |H(f_max)|^2

    where H(f_max) is the peak gain.

    Args:
        frequencies: Frequency array in Hz.
        transfer_mag_squared: |H(f)|^2 array.

    Returns:
        Equivalent noise bandwidth in Hz.
    """
    peak = np.max(transfer_mag_squared)
    if peak <= 0:
        return 0.0
    integral = np.trapz(transfer_mag_squared, frequencies)
    return float(integral / peak)
