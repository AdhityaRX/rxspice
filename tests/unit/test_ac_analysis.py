"""Tests for ACAnalysis — AC small-signal frequency-domain analysis.

Verifies Bode-plot results against analytical transfer functions for
standard filter topologies, and validates sweep generation and edge cases.
"""

import math
import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.analysis.ac_analysis import ACAnalysis, BodeResult, _generate_frequencies
from core.engine.mna_solver import MNAComponent


# ---------------------------------------------------------------------------
# Helper: build a simple RC low-pass filter
#   V1(AC=1V) --[R]--(node 2)--[C]-- GND
#   H(s) = 1 / (1 + sRC)
# ---------------------------------------------------------------------------

def _rc_lpf(R: float = 1e3, C: float = 100e-9):
    """Return an ACAnalysis pre-loaded with an RC low-pass filter."""
    ac = ACAnalysis()
    ac.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
    ac.add_component(MNAComponent("R1", "R", [1, 2], R))
    ac.add_component(MNAComponent("C1", "C", [2, 0], C))
    return ac


def _rl_hpf(R: float = 1e3, L: float = 0.1):
    """Return an ACAnalysis pre-loaded with an RL high-pass filter.

    V1(AC=1V) --[R]--(node 2)--[L]-- GND
    H(s) = sL / (R + sL)   (voltage across L)
    """
    ac = ACAnalysis()
    ac.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
    ac.add_component(MNAComponent("R1", "R", [1, 2], R))
    ac.add_component(MNAComponent("L1", "L", [2, 0], L))
    return ac


# ---------------------------------------------------------------------------
# 1. RC LPF: -3 dB at cutoff frequency
# ---------------------------------------------------------------------------

class TestRCLowPassFilter:

    def test_gain_at_cutoff_frequency(self):
        """At fc = 1/(2*pi*R*C) the gain should be approx -3.01 dB."""
        R, C = 1e3, 100e-9
        fc = 1.0 / (2.0 * math.pi * R * C)  # ~1591.55 Hz
        ac = _rc_lpf(R, C)
        result = ac.run(
            sweep_type="dec", n_points=200,
            f_start=fc * 0.99, f_stop=fc * 1.01,
            output_nodes=[2],
        )
        # Find the point closest to fc
        idx = np.argmin(np.abs(result.frequency - fc))
        assert result.magnitude_db[0, idx] == pytest.approx(-3.0103, abs=0.15)

    def test_phase_at_cutoff_frequency(self):
        """At fc the phase should be approx -45 degrees."""
        R, C = 1e3, 100e-9
        fc = 1.0 / (2.0 * math.pi * R * C)
        ac = _rc_lpf(R, C)
        result = ac.run(
            sweep_type="dec", n_points=200,
            f_start=fc * 0.99, f_stop=fc * 1.01,
            output_nodes=[2],
        )
        idx = np.argmin(np.abs(result.frequency - fc))
        assert result.phase_deg[0, idx] == pytest.approx(-45.0, abs=1.0)

    def test_gain_at_dc(self):
        """At very low frequency the gain of RC LPF should be ~0 dB."""
        ac = _rc_lpf()
        result = ac.run(
            sweep_type="lin", n_points=10,
            f_start=1.0, f_stop=10.0,
            output_nodes=[2],
        )
        # At 1 Hz, RC LPF gain is essentially 0 dB
        assert result.magnitude_db[0, 0] == pytest.approx(0.0, abs=0.01)

    def test_gain_at_high_frequency(self):
        """Well above fc, gain should roll off at -20 dB/decade."""
        R, C = 1e3, 100e-9
        fc = 1.0 / (2.0 * math.pi * R * C)
        ac = _rc_lpf(R, C)
        # 10x above fc
        f_high = fc * 10.0
        result = ac.run(
            sweep_type="lin", n_points=5,
            f_start=f_high, f_stop=f_high * 1.01,
            output_nodes=[2],
        )
        # Analytical: 20*log10(1/sqrt(1+100)) ≈ -20.04 dB
        expected = 20.0 * math.log10(1.0 / math.sqrt(1.0 + 100.0))
        assert result.magnitude_db[0, 0] == pytest.approx(expected, abs=0.3)

    def test_phase_at_dc(self):
        """At very low frequency, phase should be near 0 degrees."""
        ac = _rc_lpf()
        result = ac.run(
            sweep_type="lin", n_points=5,
            f_start=1.0, f_stop=5.0,
            output_nodes=[2],
        )
        assert result.phase_deg[0, 0] == pytest.approx(0.0, abs=0.5)

    def test_phase_at_high_frequency(self):
        """Well above fc, phase should approach -90 degrees."""
        R, C = 1e3, 100e-9
        fc = 1.0 / (2.0 * math.pi * R * C)
        f_high = fc * 100.0
        ac = _rc_lpf(R, C)
        result = ac.run(
            sweep_type="lin", n_points=5,
            f_start=f_high, f_stop=f_high * 1.01,
            output_nodes=[2],
        )
        assert result.phase_deg[0, 0] == pytest.approx(-90.0, abs=1.0)


# ---------------------------------------------------------------------------
# 2. RL High-Pass Filter
# ---------------------------------------------------------------------------

class TestRLHighPassFilter:

    def test_hpf_gain_at_cutoff(self):
        """RL HPF: fc = R/(2*pi*L). At fc gain should be ~-3 dB."""
        R, L = 1e3, 0.1  # fc = 1000/(2*pi*0.1) ≈ 1591.55 Hz
        fc = R / (2.0 * math.pi * L)
        ac = _rl_hpf(R, L)
        result = ac.run(
            sweep_type="dec", n_points=200,
            f_start=fc * 0.99, f_stop=fc * 1.01,
            output_nodes=[2],
        )
        idx = np.argmin(np.abs(result.frequency - fc))
        assert result.magnitude_db[0, idx] == pytest.approx(-3.0103, abs=0.15)

    def test_hpf_high_frequency_gain(self):
        """Well above fc, RL HPF gain should be ~0 dB (passband)."""
        R, L = 1e3, 0.1
        fc = R / (2.0 * math.pi * L)
        f_high = fc * 100.0
        ac = _rl_hpf(R, L)
        result = ac.run(
            sweep_type="lin", n_points=5,
            f_start=f_high, f_stop=f_high * 1.01,
            output_nodes=[2],
        )
        assert result.magnitude_db[0, 0] == pytest.approx(0.0, abs=0.05)

    def test_hpf_low_frequency_attenuation(self):
        """Well below fc, gain should be heavily attenuated."""
        R, L = 1e3, 0.1
        fc = R / (2.0 * math.pi * L)
        f_low = fc / 10.0
        ac = _rl_hpf(R, L)
        result = ac.run(
            sweep_type="lin", n_points=5,
            f_start=f_low, f_stop=f_low * 1.01,
            output_nodes=[2],
        )
        # Analytical: 20*log10(1/sqrt(1+100)) from the HPF perspective
        # H = jwL*R / (R + jwL) normalized differently — let's just check < -15 dB
        assert result.magnitude_db[0, 0] < -15.0


# ---------------------------------------------------------------------------
# 3. Frequency sweep types
# ---------------------------------------------------------------------------

class TestFrequencySweeps:

    def test_dec_sweep_point_count(self):
        """dec sweep with 10 pts/decade over 3 decades → 30 points."""
        freqs = _generate_frequencies("dec", 10, 1.0, 1e3)
        assert len(freqs) == 30

    def test_lin_sweep_point_count(self):
        """lin sweep with 100 total points."""
        freqs = _generate_frequencies("lin", 100, 1.0, 1e6)
        assert len(freqs) == 100

    def test_oct_sweep_point_count(self):
        """oct sweep with 5 pts/octave over log2(1000/1)≈10 octaves → 50."""
        freqs = _generate_frequencies("oct", 5, 1.0, 1e3)
        expected = int(round(5 * math.log2(1e3 / 1.0)))
        assert len(freqs) == expected

    def test_dec_sweep_logarithmic_spacing(self):
        """dec points should be geometrically spaced."""
        freqs = _generate_frequencies("dec", 10, 100.0, 1e5)
        ratios = freqs[1:] / freqs[:-1]
        # All ratios should be approximately equal (geometric series)
        assert np.std(ratios) / np.mean(ratios) < 1e-10

    def test_invalid_sweep_type(self):
        """Unknown sweep type should raise ValueError."""
        with pytest.raises(ValueError, match="Unknown sweep type"):
            _generate_frequencies("quadratic", 10, 1.0, 1e3)

    def test_invalid_fstart_log_sweep(self):
        """f_start <= 0 for log sweep should raise ValueError."""
        with pytest.raises(ValueError, match="f_start must be > 0"):
            _generate_frequencies("dec", 10, 0.0, 1e3)


# ---------------------------------------------------------------------------
# 4. Multiple output nodes
# ---------------------------------------------------------------------------

class TestMultipleOutputs:

    def test_two_output_nodes(self):
        """Voltage divider V1-R1-node2-R2-node3-C1-GND: read nodes 2 and 3."""
        ac = ACAnalysis()
        ac.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
        ac.add_component(MNAComponent("R1", "R", [1, 2], 1e3))
        ac.add_component(MNAComponent("R2", "R", [2, 3], 1e3))
        ac.add_component(MNAComponent("C1", "C", [3, 0], 100e-9))
        result = ac.run(
            sweep_type="dec", n_points=10,
            f_start=10.0, f_stop=1e6,
            output_nodes=[2, 3],
        )
        assert result.magnitude_db.shape[0] == 2
        assert result.phase_deg.shape[0] == 2
        assert result.output_nodes == [2, 3]
        # Node 2 should have higher magnitude than node 3 at high frequencies
        # because the capacitor shunts node 3 to ground
        assert result.magnitude_db[0, -1] > result.magnitude_db[1, -1]

    def test_default_output_all_nodes(self):
        """When output_nodes is None, all non-ground nodes are returned."""
        ac = ACAnalysis()
        ac.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
        ac.add_component(MNAComponent("R1", "R", [1, 2], 1e3))
        ac.add_component(MNAComponent("C1", "C", [2, 0], 100e-9))
        result = ac.run(
            sweep_type="lin", n_points=5,
            f_start=100.0, f_stop=1e3,
        )
        # Nodes 1 and 2 are non-ground nodes
        assert len(result.output_nodes) == 2


# ---------------------------------------------------------------------------
# 5. AC source selection and excitation
# ---------------------------------------------------------------------------

class TestACExcitation:

    def test_ac_magnitude_scaling(self):
        """AC source with magnitude 2 should double the output phasors."""
        R, C = 1e3, 100e-9
        ac1 = _rc_lpf(R, C)
        ac2 = _rc_lpf(R, C)

        r1 = ac1.run(sweep_type="lin", n_points=5,
                      f_start=100.0, f_stop=1e3,
                      output_nodes=[2], ac_mag=1.0)
        r2 = ac2.run(sweep_type="lin", n_points=5,
                      f_start=100.0, f_stop=1e3,
                      output_nodes=[2], ac_mag=2.0)

        # Magnitude in dB should differ by 20*log10(2) ≈ 6.02 dB
        diff = r2.magnitude_db[0] - r1.magnitude_db[0]
        np.testing.assert_allclose(diff, 20.0 * np.log10(2.0), atol=0.01)

    def test_ac_phase_excitation(self):
        """AC source with 90-degree phase should shift output phase by +90."""
        R, C = 1e3, 100e-9
        ac1 = _rc_lpf(R, C)
        ac2 = _rc_lpf(R, C)

        r1 = ac1.run(sweep_type="lin", n_points=5,
                      f_start=100.0, f_stop=500.0,
                      output_nodes=[2], ac_phase=0.0)
        r2 = ac2.run(sweep_type="lin", n_points=5,
                      f_start=100.0, f_stop=500.0,
                      output_nodes=[2], ac_phase=90.0)

        phase_diff = r2.phase_deg[0] - r1.phase_deg[0]
        np.testing.assert_allclose(phase_diff, 90.0, atol=0.5)


# ---------------------------------------------------------------------------
# 6. BodeResult structure
# ---------------------------------------------------------------------------

class TestBodeResult:

    def test_result_shapes(self):
        """Output arrays should have consistent shapes."""
        ac = _rc_lpf()
        result = ac.run(
            sweep_type="lin", n_points=50,
            f_start=10.0, f_stop=1e5,
            output_nodes=[2],
        )
        assert result.frequency.shape == (50,)
        assert result.magnitude_db.shape == (1, 50)
        assert result.phase_deg.shape == (1, 50)
        assert result.complex_voltage.shape == (1, 50)

    def test_complex_voltage_consistency(self):
        """magnitude_db and phase_deg should match the complex_voltage field."""
        ac = _rc_lpf()
        result = ac.run(
            sweep_type="dec", n_points=10,
            f_start=10.0, f_stop=1e5,
            output_nodes=[2],
        )
        recomputed_mag = 20.0 * np.log10(np.abs(result.complex_voltage))
        recomputed_phase = np.degrees(np.angle(result.complex_voltage))
        np.testing.assert_allclose(result.magnitude_db, recomputed_mag, atol=1e-10)
        np.testing.assert_allclose(result.phase_deg, recomputed_phase, atol=1e-10)


# ---------------------------------------------------------------------------
# 7. Error handling
# ---------------------------------------------------------------------------

class TestErrorHandling:

    def test_no_ac_source_raises(self):
        """Circuit with no voltage source should raise ValueError."""
        ac = ACAnalysis()
        ac.add_component(MNAComponent("R1", "R", [1, 0], 1e3))
        ac.add_component(MNAComponent("I1", "I", [0, 1], 0.001))
        with pytest.raises(ValueError, match="No AC source"):
            ac.run(sweep_type="lin", n_points=5,
                   f_start=100.0, f_stop=1e3,
                   output_nodes=[1])

    def test_invalid_output_node_raises(self):
        """Requesting a node that does not exist should raise ValueError."""
        ac = _rc_lpf()
        with pytest.raises(ValueError, match="Output node 99"):
            ac.run(sweep_type="lin", n_points=5,
                   f_start=100.0, f_stop=1e3,
                   output_nodes=[99])


# ---------------------------------------------------------------------------
# Run directly
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
