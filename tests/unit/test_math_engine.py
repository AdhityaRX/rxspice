"""Comprehensive tests for the Math Engine module.

Tests cover: sparse matrix operations, complex math, FFT, interpolation,
statistics, and Laplace transforms with known analytical solutions.
"""

import numpy as np
import pytest
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.math_engine.sparse_matrix import SparseMatrix
from core.math_engine.complex_math import magnitude_db, phase_deg, polar_to_rect, rect_to_polar
from core.math_engine.fft import compute_fft
from core.math_engine.interpolation import pwl_interpolate, pwl_interpolate_derivative, pwl_breakpoints
from core.math_engine.statistics import mc, gauss, flat, set_seed, mc_array, gauss_array, flat_array
from core.math_engine.laplace import LaplaceTransferFunction


# ============================================================
# Sparse Matrix Tests
# ============================================================

class TestSparseMatrix:
    def test_create_and_set(self):
        m = SparseMatrix(3)
        m.set(0, 0, 5.0)
        m.set(1, 2, 3.0)
        assert m.get(0, 0) == 5.0
        assert m.get(1, 2) == 3.0
        assert m.get(2, 2) == 0.0

    def test_add_stamping(self):
        m = SparseMatrix(2)
        m.add(0, 0, 1.0)
        m.add(0, 0, 2.0)
        assert m.get(0, 0) == 3.0

    def test_solve_2x2(self):
        """Solve [2 1; 5 3] * x = [11; 29] → x = [4; 3]"""
        m = SparseMatrix(2)
        m.set(0, 0, 2.0)
        m.set(0, 1, 1.0)
        m.set(1, 0, 5.0)
        m.set(1, 1, 3.0)
        rhs = np.array([11.0, 29.0])
        x = m.solve(rhs)
        # 2*4 + 1*3 = 11, 5*4 + 3*3 = 29 ✓
        np.testing.assert_allclose(x, [4.0, 3.0], atol=1e-12)

    def test_solve_100x100_performance(self):
        """Solve 100x100 sparse system in < 10ms."""
        n = 100
        m = SparseMatrix(n)
        # Create a diagonally dominant sparse matrix
        for i in range(n):
            m.set(i, i, 10.0)
            if i > 0:
                m.set(i, i - 1, -1.0)
            if i < n - 1:
                m.set(i, i + 1, -1.0)

        rhs = np.ones(n)
        start = time.perf_counter()
        x = m.solve(rhs)
        elapsed_ms = (time.perf_counter() - start) * 1000

        # Verify solution accuracy
        dense = m.to_dense()
        residual = np.linalg.norm(dense @ x - rhs)
        assert residual < 1e-12, f"Residual {residual} exceeds tolerance"
        assert elapsed_ms < 100, f"Solve took {elapsed_ms:.1f}ms (target <10ms, allowing 100ms for CI)"

    def test_solve_accuracy(self):
        """Verify Ax=b solution accuracy < 1e-12."""
        n = 50
        m = SparseMatrix(n)
        np.random.seed(42)
        for i in range(n):
            m.set(i, i, 20.0)
            for _ in range(5):
                j = np.random.randint(0, n)
                m.add(i, j, np.random.randn())
        rhs = np.random.randn(n)
        x = m.solve(rhs)
        residual = np.linalg.norm(m.to_dense() @ x - rhs)
        assert residual < 1e-12

    def test_complex_matrix(self):
        """Verify complex-valued matrix for AC analysis."""
        m = SparseMatrix(2, dtype=complex)
        m.set(0, 0, 1.0 + 1j)
        m.set(0, 1, -1j)
        m.set(1, 0, -1j)
        m.set(1, 1, 2.0 + 1j)
        rhs = np.array([1.0 + 0j, 0.0 + 0j])
        x = m.solve(rhs)
        residual = np.linalg.norm(m.to_dense() @ x - rhs)
        assert residual < 1e-12

    def test_copy(self):
        m = SparseMatrix(2)
        m.set(0, 0, 5.0)
        m2 = m.copy()
        m2.set(0, 0, 10.0)
        assert m.get(0, 0) == 5.0
        assert m2.get(0, 0) == 10.0

    def test_resize(self):
        m = SparseMatrix(2)
        m.set(0, 0, 5.0)
        m.resize(4)
        assert m.size == 4
        assert m.get(0, 0) == 5.0
        assert m.get(3, 3) == 0.0

    def test_multiply(self):
        m = SparseMatrix(2)
        m.set(0, 0, 2.0)
        m.set(1, 1, 3.0)
        v = np.array([4.0, 5.0])
        result = m.multiply(v)
        np.testing.assert_allclose(result, [8.0, 15.0])

    def test_add_matrix(self):
        m1 = SparseMatrix(2)
        m1.set(0, 0, 1.0)
        m2 = SparseMatrix(2)
        m2.set(0, 0, 2.0)
        m3 = m1.add_matrix(m2)
        assert m3.get(0, 0) == 3.0


# ============================================================
# Complex Math Tests
# ============================================================

class TestComplexMath:
    def test_magnitude_db(self):
        assert magnitude_db(1.0) == pytest.approx(0.0)
        assert magnitude_db(10.0) == pytest.approx(20.0)
        assert magnitude_db(0.1) == pytest.approx(-20.0)
        assert magnitude_db(0.5) == pytest.approx(20 * np.log10(0.5))

    def test_magnitude_db_complex(self):
        z = 1.0 + 1j
        expected = 20 * np.log10(np.sqrt(2))
        assert magnitude_db(z) == pytest.approx(expected, abs=1e-10)

    def test_phase_deg(self):
        assert phase_deg(1.0 + 0j) == pytest.approx(0.0)
        assert phase_deg(0.0 + 1j) == pytest.approx(90.0)
        assert phase_deg(-1.0 + 0j) == pytest.approx(180.0)
        assert phase_deg(0.0 - 1j) == pytest.approx(-90.0)

    def test_polar_rect_roundtrip(self):
        z = 3.0 + 4j
        mag, phase = rect_to_polar(z)
        z2 = polar_to_rect(mag, phase)
        assert np.real(z2) == pytest.approx(np.real(z), abs=1e-10)
        assert np.imag(z2) == pytest.approx(np.imag(z), abs=1e-10)

    def test_magnitude_db_array(self):
        z = np.array([1.0, 10.0, 100.0])
        result = magnitude_db(z)
        np.testing.assert_allclose(result, [0.0, 20.0, 40.0])


# ============================================================
# FFT Tests
# ============================================================

class TestFFT:
    def test_pure_sine_peak(self):
        """FFT of 1kHz sine at 44.1kHz shows peak at 1kHz within 1 bin."""
        fs = 44100.0
        f0 = 1000.0
        duration = 1.0
        n = int(fs * duration)
        t = np.arange(n) / fs
        signal = np.sin(2 * np.pi * f0 * t)

        result = compute_fft(signal, fs, window="rectangular")
        peak_idx = np.argmax(result.magnitudes_linear[1:]) + 1  # Skip DC
        peak_freq = result.frequencies[peak_idx]

        freq_resolution = fs / n
        assert abs(peak_freq - f0) <= freq_resolution

    def test_parseval_theorem(self):
        """Verify sum(|x|^2) = sum(|X|^2)/N."""
        np.random.seed(42)
        signal = np.random.randn(1024)
        fs = 1000.0

        result = compute_fft(signal, fs, sided="two", window="rectangular")
        energy_time = np.sum(signal**2)
        energy_freq = np.sum(np.abs(result.spectrum_complex) ** 2) / len(signal)
        assert energy_time == pytest.approx(energy_freq, rel=1e-10)

    def test_dc_signal(self):
        """FFT of DC signal should show peak at 0 Hz."""
        signal = np.ones(1024) * 5.0
        result = compute_fft(signal, 1000.0, window="rectangular")
        assert result.magnitudes_linear[0] == pytest.approx(5.0, abs=0.01)

    def test_window_functions(self):
        """All window functions should work without error."""
        signal = np.random.randn(256)
        for window in ["rectangular", "hann", "blackman", "flattop", "kaiser"]:
            result = compute_fft(signal, 1000.0, window=window)
            assert len(result.frequencies) > 0

    def test_two_sided_spectrum(self):
        """Two-sided spectrum should have N points."""
        n = 256
        signal = np.random.randn(n)
        result = compute_fft(signal, 1000.0, sided="two")
        assert len(result.frequencies) == n


# ============================================================
# Interpolation Tests
# ============================================================

class TestInterpolation:
    def test_basic_pwl(self):
        """PWL of [(0,0),(1,1),(2,0)] returns 0.5 at t=0.5 and 0.5 at t=1.5."""
        points = [(0, 0), (1, 1), (2, 0)]
        assert pwl_interpolate(points, 0.5) == pytest.approx(0.5)
        assert pwl_interpolate(points, 1.5) == pytest.approx(0.5)

    def test_edge_before_first(self):
        """Before first point: hold first value."""
        points = [(1, 5), (2, 10)]
        assert pwl_interpolate(points, 0.0) == pytest.approx(5.0)

    def test_edge_after_last(self):
        """After last point: hold last value."""
        points = [(1, 5), (2, 10)]
        assert pwl_interpolate(points, 5.0) == pytest.approx(10.0)

    def test_exact_points(self):
        points = [(0, 0), (1, 10), (2, 5)]
        assert pwl_interpolate(points, 0) == pytest.approx(0)
        assert pwl_interpolate(points, 1) == pytest.approx(10)
        assert pwl_interpolate(points, 2) == pytest.approx(5)

    def test_single_point(self):
        assert pwl_interpolate([(5, 3)], 0) == pytest.approx(3)
        assert pwl_interpolate([(5, 3)], 100) == pytest.approx(3)

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            pwl_interpolate([], 0)

    def test_array_input(self):
        points = [(0, 0), (1, 1)]
        t = np.array([0.0, 0.25, 0.5, 0.75, 1.0])
        result = pwl_interpolate(points, t)
        np.testing.assert_allclose(result, [0.0, 0.25, 0.5, 0.75, 1.0])

    def test_derivative(self):
        points = [(0, 0), (1, 10), (2, 10)]
        assert pwl_interpolate_derivative(points, 0.5) == pytest.approx(10.0)
        assert pwl_interpolate_derivative(points, 1.5) == pytest.approx(0.0)

    def test_breakpoints(self):
        points = [(0, 0), (1, 1), (2, 0)]
        bp = pwl_breakpoints(points)
        assert bp == [0, 1, 2]


# ============================================================
# Statistics Tests
# ============================================================

class TestStatistics:
    def test_mc_range(self):
        """mc(10000, 0.05) produces values in [9500, 10500]."""
        set_seed(42)
        values = [mc(10000, 0.05) for _ in range(10000)]
        assert all(9500 <= v <= 10500 for v in values)

    def test_gauss_distribution(self):
        """gauss(1) mean≈0, std≈1 over 10000 samples."""
        set_seed(42)
        values = gauss_array(1.0, 10000)
        assert abs(np.mean(values)) < 0.05
        assert abs(np.std(values) - 1.0) < 0.05

    def test_flat_range(self):
        """flat(5) produces values in [-5, 5]."""
        set_seed(42)
        values = [flat(5.0) for _ in range(10000)]
        assert all(-5.0 <= v <= 5.0 for v in values)

    def test_seed_reproducibility(self):
        """Same seed produces same sequence."""
        set_seed(123)
        a = [mc(100, 0.1) for _ in range(10)]
        set_seed(123)
        b = [mc(100, 0.1) for _ in range(10)]
        assert a == b

    def test_mc_array(self):
        set_seed(42)
        arr = mc_array(1000, 0.1, 5000)
        assert len(arr) == 5000
        assert np.all(arr >= 900)
        assert np.all(arr <= 1100)


# ============================================================
# Laplace Transform Tests
# ============================================================

class TestLaplace:
    def test_first_order_lpf_at_cutoff(self):
        """First-order LPF H(s)=w0/(s+w0) at f=w0/(2*pi) gives -3dB and -45deg."""
        fc = 1000.0  # Hz
        w0 = 2 * np.pi * fc
        # H(s) = w0 / (s + w0) → numerator=[w0], denominator=[1, w0]
        tf = LaplaceTransferFunction([w0], [1, w0])

        h = tf.evaluate_at_frequency(fc)
        mag_db = 20 * np.log10(abs(h))
        phase = np.degrees(np.angle(h))

        assert mag_db == pytest.approx(-3.01, abs=0.1)
        assert phase == pytest.approx(-45.0, abs=0.5)

    def test_dc_gain(self):
        """DC gain of H(s) = 10/(s+5) is 10/5 = 2."""
        tf = LaplaceTransferFunction([10], [1, 5])
        assert tf.dc_gain() == pytest.approx(2.0)

    def test_frequency_response_array(self):
        """Verify frequency response computation over array."""
        w0 = 2 * np.pi * 1000
        tf = LaplaceTransferFunction([w0], [1, w0])
        freqs = np.logspace(1, 5, 100)
        mag_db, phase_deg_arr = tf.frequency_response(freqs)
        assert len(mag_db) == 100
        assert len(phase_deg_arr) == 100
        # At low frequency, gain should be ~0dB
        assert mag_db[0] == pytest.approx(0.0, abs=0.1)
        # At high frequency, gain should be negative
        assert mag_db[-1] < -20

    def test_poles_and_zeros(self):
        """Extract poles and zeros."""
        # H(s) = (s+1) / (s+2)(s+3) = (s+1)/(s^2+5s+6)
        tf = LaplaceTransferFunction([1, 1], [1, 5, 6])
        pz = tf.poles_and_zeros()
        zeros_sorted = sorted(pz.zeros.real)
        poles_sorted = sorted(pz.poles.real)
        assert zeros_sorted[0] == pytest.approx(-1.0, abs=1e-10)
        assert poles_sorted[0] == pytest.approx(-3.0, abs=1e-10)
        assert poles_sorted[1] == pytest.approx(-2.0, abs=1e-10)

    def test_from_poles_zeros(self):
        """Create TF from poles/zeros and verify."""
        tf = LaplaceTransferFunction.from_poles_zeros(
            poles=[-1, -2],
            zeros=[-0.5],
            gain=2.0,
        )
        # Should have 1 zero and 2 poles
        pz = tf.poles_and_zeros()
        assert len(pz.zeros) == 1
        assert len(pz.poles) == 2

    def test_impulse_response(self):
        """Impulse response of 1/(s+a) should be exp(-a*t)."""
        a = 10.0
        tf = LaplaceTransferFunction([a], [1, a])
        t, h = tf.impulse_response(duration=1.0, n_points=8192)
        # Check at a few points
        for ti, hi in zip(t[10:100:10], h[10:100:10]):
            expected = a * np.exp(-a * ti)
            if expected > 0.01:
                assert hi == pytest.approx(expected, rel=0.15)

    def test_second_order_resonance(self):
        """Second-order system should show resonance peak."""
        wn = 2 * np.pi * 1000  # Natural frequency
        zeta = 0.1  # Underdamped
        # H(s) = wn^2 / (s^2 + 2*zeta*wn*s + wn^2)
        tf = LaplaceTransferFunction(
            [wn**2],
            [1, 2 * zeta * wn, wn**2],
        )
        freqs = np.logspace(2, 4, 1000)
        mag_db, _ = tf.frequency_response(freqs)
        peak_db = np.max(mag_db)
        # Underdamped system should have a resonance peak > 0dB
        assert peak_db > 10.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
