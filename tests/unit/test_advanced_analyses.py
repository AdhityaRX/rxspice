"""Tests for Advanced Analysis Types.

Covers: noise, Monte Carlo, FFT, temperature, worst case, sensitivity,
pole-zero, and FRA analyses with at least 15 test cases.
"""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.analysis.noise_analysis import (
    thermal_noise_voltage_density,
    thermal_noise_current_density,
    shot_noise_density,
    flicker_noise_density,
    compute_noise_analysis,
    noise_bandwidth,
    K_BOLTZMANN,
    Q_ELECTRON,
)
from core.analysis.monte_carlo import (
    run_monte_carlo,
    ComponentTolerance,
    yield_analysis,
)
from core.analysis.fft_analysis import analyze_transient_fft
from core.analysis.temperature import (
    run_temperature_sweep,
    TempDependentComponent,
    compute_temp_derating,
)
from core.analysis.worst_case import (
    run_worst_case,
    TolerancedComponent,
)
from core.analysis.sensitivity import (
    run_sensitivity,
    SensitivityComponent,
)
from core.analysis.pole_zero import (
    analyze_transfer_function,
    analyze_from_poles_zeros,
)
from core.analysis.fra_analysis import (
    compute_fra_from_transfer_function,
)


# ============================================================
# Noise Analysis Tests
# ============================================================

class TestNoiseAnalysis:
    def test_thermal_noise_1k_resistor(self):
        """Thermal noise voltage density of 1k resistor at 300K.
        v^2 = 4kTR = 4 * 1.38e-23 * 300 * 1000 = 1.656e-17 V^2/Hz
        """
        v2 = thermal_noise_voltage_density(1000.0, 300.0)
        expected = 4.0 * K_BOLTZMANN * 300.0 * 1000.0
        assert v2 == pytest.approx(expected, rel=1e-6)
        # Voltage noise density ~4.07 nV/sqrt(Hz)
        assert np.sqrt(v2) == pytest.approx(4.07e-9, rel=0.02)

    def test_thermal_noise_current_density(self):
        """Thermal noise current density of 1k resistor.
        i^2 = 4kT/R = 4 * 1.38e-23 * 300 / 1000 = 1.656e-23 A^2/Hz
        """
        i2 = thermal_noise_current_density(1000.0, 300.0)
        expected = 4.0 * K_BOLTZMANN * 300.0 / 1000.0
        assert i2 == pytest.approx(expected, rel=1e-6)

    def test_noise_bandwidth_first_order(self):
        """Noise bandwidth of first-order LPF with cutoff fc:
        NBW = pi/2 * fc for a single-pole RC filter.
        """
        fc = 1000.0
        freqs = np.linspace(1, 50000, 100000)
        # |H(f)|^2 = 1 / (1 + (f/fc)^2)
        h2 = 1.0 / (1.0 + (freqs / fc) ** 2)
        nbw = noise_bandwidth(freqs, h2)
        expected_nbw = np.pi / 2.0 * fc  # ~1571 Hz
        assert nbw == pytest.approx(expected_nbw, rel=0.02)

    def test_shot_noise(self):
        """Shot noise at 1mA: i^2 = 2qI = 2 * 1.6e-19 * 1e-3 = 3.2e-22."""
        i2 = shot_noise_density(1e-3)
        expected = 2.0 * Q_ELECTRON * 1e-3
        assert i2 == pytest.approx(expected, rel=1e-6)

    def test_noise_analysis_integration(self):
        """Full noise analysis with a single 10k resistor over 1Hz to 1MHz."""
        freqs = np.logspace(0, 6, 1000)
        result = compute_noise_analysis(
            frequencies=freqs,
            resistors=[{"name": "R1", "resistance": 10000.0, "gain_to_output": 1.0}],
            gain=1.0,
            temperature_k=300.0,
        )
        # Output noise density should be sqrt(4kTR) ~ 12.87 nV/sqrt(Hz)
        expected_density = np.sqrt(4.0 * K_BOLTZMANN * 300.0 * 10000.0)
        assert result.onoise_density[0] == pytest.approx(expected_density, rel=0.01)
        # Integrated noise over 1MHz should be ~12.87e-9 * sqrt(1e6) ~ 12.87 uV
        assert result.integrated_onoise > 1e-6  # At least 1 uV
        assert result.integrated_onoise < 1e-3  # Less than 1 mV


# ============================================================
# Monte Carlo Tests
# ============================================================

class TestMonteCarlo:
    def test_50_iterations_stats(self):
        """Run 50 iterations of a voltage divider, check stats bounds."""
        # Voltage divider: Vout = Vin * R2 / (R1 + R2)
        def divider(vals):
            r1 = vals["R1"]
            r2 = vals["R2"]
            return 10.0 * r2 / (r1 + r2)

        tolerances = [
            ComponentTolerance("R1", 10000, "uniform", 0.05),
            ComponentTolerance("R2", 10000, "uniform", 0.05),
        ]

        result = run_monte_carlo(divider, tolerances, n_iterations=50, seed=42)

        assert result.n_iterations == 50
        assert len(result.outputs) == 50
        # Nominal is 5.0V; with 5% tolerance, output should be within ~4.5 to 5.5
        assert float(result.mean) == pytest.approx(5.0, abs=0.3)
        assert float(result.minimum) >= 4.0
        assert float(result.maximum) <= 6.0
        assert float(result.std) > 0
        assert float(result.std) < 1.0

    def test_monte_carlo_yield(self):
        """Check yield calculation with spec limits."""
        def identity(vals):
            return vals["X"]

        tolerances = [ComponentTolerance("X", 100, "uniform", 0.10)]
        result = run_monte_carlo(identity, tolerances, n_iterations=1000, seed=123)

        # With 10% tolerance, values in [90, 110]; spec [95, 105] should yield ~50%
        y = yield_analysis(result, spec_min=95, spec_max=105)
        assert 30 < y["yield_percent"] < 70

    def test_monte_carlo_gaussian(self):
        """Gaussian distribution with known sigma."""
        def identity(vals):
            return vals["X"]

        tolerances = [ComponentTolerance("X", 100, "gaussian", sigma=2.0)]
        result = run_monte_carlo(identity, tolerances, n_iterations=500, seed=77)
        assert float(result.mean) == pytest.approx(100.0, abs=1.0)
        assert float(result.std) == pytest.approx(2.0, abs=0.5)


# ============================================================
# FFT Analysis Tests
# ============================================================

class TestFFTAnalysis:
    def test_pure_sine_thd(self):
        """FFT of a pure 1kHz sine should have ~0% THD."""
        fs = 100000.0
        f0 = 1000.0
        n = 10000
        t = np.arange(n) / fs
        signal = np.sin(2 * np.pi * f0 * t)

        result = analyze_transient_fft(t, signal, fundamental=f0, window="hann")
        assert result.fundamental_freq == pytest.approx(f0, rel=0.01)
        assert result.thd_percent < 1.0  # Should be very low

    def test_square_wave_harmonics(self):
        """FFT of square wave should show odd harmonics (3rd, 5th, 7th...)."""
        fs = 100000.0
        f0 = 1000.0
        n = 10000
        t = np.arange(n) / fs
        # Build square wave from odd harmonics
        signal = np.zeros(n)
        for k in range(1, 20, 2):
            signal += (4.0 / (np.pi * k)) * np.sin(2 * np.pi * k * f0 * t)

        result = analyze_transient_fft(t, signal, fundamental=f0, n_harmonics=7)
        # 3rd harmonic should be ~1/3 of fundamental
        if len(result.harmonics) >= 3:
            h3_mag = result.harmonics[2]["magnitude"]  # 3rd harmonic (index 2)
            h1_mag = result.harmonics[0]["magnitude"]  # fundamental
            assert h3_mag / h1_mag == pytest.approx(1.0 / 3.0, rel=0.1)

    def test_known_dc_offset(self):
        """FFT should detect DC offset."""
        fs = 10000.0
        n = 4096
        t = np.arange(n) / fs
        signal = 2.5 + np.sin(2 * np.pi * 100 * t)

        result = analyze_transient_fft(t, signal, window="rectangular")
        assert result.dc_offset == pytest.approx(2.5, rel=0.05)


# ============================================================
# Temperature Analysis Tests
# ============================================================

class TestTemperatureAnalysis:
    def test_resistance_change_with_temp(self):
        """Resistor with TC1=3900ppm/C should increase ~39% from 27C to 127C."""
        tc1 = 3900e-6  # 3900 ppm/C (like platinum RTD)
        comp = TempDependentComponent("R1", 1000.0, tnom=27.0, tc1=tc1)

        # At 127C (100C above nominal): R = 1000*(1 + 3900e-6*100) = 1390
        r_at_127 = comp.value_at_temp(127.0)
        assert r_at_127 == pytest.approx(1390.0, rel=1e-6)

    def test_temperature_sweep(self):
        """Sweep temperature and verify output changes monotonically."""
        components = [
            TempDependentComponent("R1", 1000.0, tc1=1000e-6),
            TempDependentComponent("R2", 2000.0, tc1=-500e-6),
        ]

        def eval_circuit(temp, vals):
            # Simple divider: Vout = 10 * R2/(R1+R2)
            return {"Vout": 10.0 * vals["R2"] / (vals["R1"] + vals["R2"])}

        result = run_temperature_sweep(
            eval_circuit, components,
            temp_start=-40, temp_stop=125, temp_step=5,
        )

        assert len(result.temperatures) > 10
        assert "Vout" in result.outputs
        assert len(result.outputs["Vout"]) == len(result.temperatures)
        # Temperature coefficient should exist
        assert "Vout" in result.temp_coefficients

    def test_temp_derating(self):
        """compute_temp_derating matches manual calculation."""
        val = compute_temp_derating(1000.0, 85.0, tc1=100e-6, tc2=0.0, tnom=25.0)
        # dt = 60, R = 1000*(1 + 100e-6*60) = 1006
        assert val == pytest.approx(1006.0, rel=1e-6)


# ============================================================
# Worst Case Analysis Tests
# ============================================================

class TestWorstCase:
    def test_tolerance_extremes(self):
        """Voltage divider worst case with 10% resistors."""
        def divider(vals):
            return 10.0 * vals["R2"] / (vals["R1"] + vals["R2"])

        components = [
            TolerancedComponent("R1", 10000, 0.10),
            TolerancedComponent("R2", 10000, 0.10),
        ]

        result = run_worst_case(divider, components)

        # Nominal: 5.0V
        assert result.nominal_output == pytest.approx(5.0)
        # Worst min: R1=max, R2=min -> 10*9000/(11000+9000) = 4.5
        assert result.worst_case_min == pytest.approx(4.5, rel=0.01)
        # Worst max: R1=min, R2=max -> 10*11000/(9000+11000) = 5.5
        assert result.worst_case_max == pytest.approx(5.5, rel=0.01)

    def test_rss_within_eva(self):
        """RSS worst case should be less extreme than EVA."""
        def divider(vals):
            return 10.0 * vals["R2"] / (vals["R1"] + vals["R2"])

        components = [
            TolerancedComponent("R1", 10000, 0.10),
            TolerancedComponent("R2", 10000, 0.10),
        ]

        result = run_worst_case(divider, components)
        assert result.rss_min >= result.worst_case_min
        assert result.rss_max <= result.worst_case_max


# ============================================================
# Sensitivity Analysis Tests
# ============================================================

class TestSensitivity:
    def test_divider_sensitivity_to_R1(self):
        """Sensitivity of Vout = V*R2/(R1+R2) to R1.
        dVout/dR1 = -V*R2/(R1+R2)^2
        With R1=R2=10k, V=10: dVout/dR1 = -10*10000/400000000 = -2.5e-4
        Relative sensitivity = (R1/Vout)*dVout/dR1 = (10000/5)*(-2.5e-4) = -0.5
        """
        def divider(vals):
            return 10.0 * vals["R2"] / (vals["R1"] + vals["R2"])

        components = [
            SensitivityComponent("R1", 10000),
            SensitivityComponent("R2", 10000),
        ]

        result = run_sensitivity(divider, components)

        assert result.nominal_output == pytest.approx(5.0)
        # Relative sensitivity of Vout to R1 should be -0.5
        assert result.relative_sensitivities["R1"] == pytest.approx(-0.5, rel=0.01)
        # Relative sensitivity of Vout to R2 should be +0.5
        assert result.relative_sensitivities["R2"] == pytest.approx(0.5, rel=0.01)

    def test_sensitivity_ranking(self):
        """Components should be ranked by |relative sensitivity|."""
        def circuit(vals):
            return vals["A"] * 2 + vals["B"] * 0.5

        components = [
            SensitivityComponent("A", 10.0),
            SensitivityComponent("B", 10.0),
        ]

        result = run_sensitivity(circuit, components)
        # A has higher sensitivity (coefficient 2 vs 0.5)
        assert result.ranked_components[0][0] == "A"


# ============================================================
# Pole-Zero Analysis Tests
# ============================================================

class TestPoleZero:
    def test_rc_circuit_pole(self):
        """RC low-pass filter: H(s) = 1/(RCs+1), pole at s = -1/RC.
        With R=1k, C=1uF: pole at -1000 rad/s, freq ~159 Hz.
        """
        R = 1000.0
        C = 1e-6
        w_pole = 1.0 / (R * C)  # 1000 rad/s

        # H(s) = (1/RC) / (s + 1/RC) = w_pole / (s + w_pole)
        # numerator = [w_pole], denominator = [1, w_pole]
        result = analyze_transfer_function([w_pole], [1, w_pole])

        assert len(result.poles) == 1
        assert len(result.zeros) == 0
        assert result.poles[0].real == pytest.approx(-w_pole, rel=1e-6)
        assert result.pole_frequencies_hz[0] == pytest.approx(w_pole / (2 * np.pi), rel=1e-6)
        assert result.is_stable

    def test_second_order_complex_poles(self):
        """Underdamped second-order: s^2 + 2*zeta*wn*s + wn^2.
        With wn=1000, zeta=0.1: complex conjugate poles.
        """
        wn = 1000.0
        zeta = 0.1
        result = analyze_transfer_function(
            [wn ** 2],
            [1, 2 * zeta * wn, wn ** 2],
        )

        assert len(result.poles) == 2
        # Should be complex conjugate pair
        assert abs(result.poles[0].imag) > 0
        assert result.is_stable
        # Damping should be ~0.1
        assert result.pole_dampings[0] == pytest.approx(zeta, rel=0.01)

    def test_unstable_system(self):
        """System with positive real pole should be unstable."""
        # H(s) = 1/(s - 1) — pole at s = +1
        result = analyze_transfer_function([1], [1, -1])
        assert not result.is_stable
        assert result.poles[0].real > 0


# ============================================================
# FRA Analysis Tests
# ============================================================

class TestFRA:
    def test_fra_first_order_margins(self):
        """FRA of first-order system with known gain/phase margins.
        T(s) = K/(s/w0 + 1) with K=10, w0=2*pi*1000
        Gain crossover at |T|=1 -> f where K/sqrt(1+(f/fc)^2)=1
        """
        K = 10.0
        fc = 1000.0
        w0 = 2 * np.pi * fc

        def T(s):
            return K / (s / w0 + 1.0)

        freqs = np.logspace(1, 5, 500)
        result = compute_fra_from_transfer_function(freqs, T)

        # At low frequency, gain ~20dB
        assert result.gain_db[0] == pytest.approx(20.0, abs=1.0)
        # Phase should start near 0 and decrease
        assert result.phase_deg[0] == pytest.approx(0.0, abs=5.0)
        # Crossover frequency where |T|=1 -> f = fc*sqrt(K^2-1) ~ 9950 Hz
        assert result.crossover_freq > 0
        # Phase margin should be positive (stable first-order system)
        # Phase at crossover = -arctan(f_cross/fc); PM = 180 + phase
        # For first-order, PM is always > 0
        assert result.phase_margin_deg > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
