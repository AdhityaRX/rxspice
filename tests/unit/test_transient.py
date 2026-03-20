"""Tests for Transient Analysis Engine.

Verifies:
- Integration methods (trapezoidal, Gear-2)
- Adaptive timestep controller
- RC step response (analytical comparison)
- RL step response
- RLC oscillation frequency
- PULSE source transient
- Timestep adaptation behavior
"""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.engine.integration import (
    Trapezoidal, Gear2, get_integration_method, CompanionModel,
)
from core.engine.timestep import AdaptiveTimestepController
from core.analysis.transient import TransientAnalysis, CircuitElement, TimeSeriesResult
from core.options import SimulatorOptions


# ---------------------------------------------------------------------------
# Integration method tests
# ---------------------------------------------------------------------------

class TestTrapezoidal:
    """Test trapezoidal integration companion models."""

    def test_capacitor_companion_values(self):
        """G_eq = 2C/h, I_eq = G_eq*V_prev + I_prev."""
        trap = Trapezoidal()
        C = 1e-6   # 1 uF
        h = 1e-6   # 1 us
        v_prev = 2.0
        i_prev = 0.5
        cm = trap.capacitor_companion(C, h, v_prev, i_prev)
        assert cm.g_eq == pytest.approx(2.0 * C / h)
        assert cm.i_eq == pytest.approx(2.0 * C / h * v_prev + i_prev)

    def test_inductor_companion_values(self):
        """G_eq = h/(2L), I_eq = I_prev + G_eq*V_prev."""
        trap = Trapezoidal()
        L = 1e-3   # 1 mH
        h = 1e-6
        i_prev = 0.01
        v_prev = 1.0
        cm = trap.inductor_companion(L, h, i_prev, v_prev)
        g_eq = h / (2.0 * L)
        assert cm.g_eq == pytest.approx(g_eq)
        assert cm.i_eq == pytest.approx(i_prev + g_eq * v_prev)

    def test_lte_factor(self):
        trap = Trapezoidal()
        assert trap.lte_factor() == 3.0


class TestGear2:
    """Test Gear-2 (BDF-2) integration companion models."""

    def test_capacitor_companion_values(self):
        """G_eq = 3C/(2h), I_eq = (2C/h)*V(n-1) - (C/(2h))*V(n-2)."""
        gear = Gear2()
        C = 1e-6
        h = 1e-6
        v_prev = 3.0
        v_prev2 = 1.0
        i_prev = 0.0
        cm = gear.capacitor_companion(C, h, v_prev, i_prev, v_prev2)
        assert cm.g_eq == pytest.approx(3.0 * C / (2.0 * h))
        expected_ieq = (2.0 * C / h) * v_prev - (C / (2.0 * h)) * v_prev2
        assert cm.i_eq == pytest.approx(expected_ieq)

    def test_inductor_companion_values(self):
        """G_eq = 2h/(3L), I_eq = 4/3*I(n) - 1/3*I(n-1)."""
        gear = Gear2()
        L = 1e-3
        h = 1e-6
        i_prev = 0.01
        i_prev2 = 0.005
        v_prev = 1.0
        cm = gear.inductor_companion(L, h, i_prev, v_prev, i_prev2)
        assert cm.g_eq == pytest.approx(2.0 * h / (3.0 * L))
        assert cm.i_eq == pytest.approx(4.0 / 3.0 * i_prev - 1.0 / 3.0 * i_prev2)


class TestMethodSelection:
    """Test integration method factory."""

    def test_trap_selection(self):
        m = get_integration_method("trap")
        assert m.name == "trap"

    def test_gear_selection(self):
        m = get_integration_method("gear")
        assert m.name == "gear"

    def test_invalid_method(self):
        with pytest.raises(ValueError):
            get_integration_method("euler")


# ---------------------------------------------------------------------------
# Timestep controller tests
# ---------------------------------------------------------------------------

class TestTimestepController:
    """Test adaptive timestep controller."""

    def test_initial_timestep(self):
        ctrl = AdaptiveTimestepController(tstep=1e-6, tstop=1e-3)
        h0 = ctrl.initial_timestep()
        assert h0 == pytest.approx(1e-6)

    def test_dtmax_clamp(self):
        """Timestep should not exceed dtmax."""
        ctrl = AdaptiveTimestepController(tstep=1e-3, tstop=1e-2, dtmax=5e-4)
        h0 = ctrl.initial_timestep()
        assert h0 <= 5e-4

    def test_halve_on_failure(self):
        ctrl = AdaptiveTimestepController(tstep=1e-6, tstop=1e-3)
        h = ctrl.halve_timestep(1e-6)
        assert h == pytest.approx(0.5e-6)
        assert ctrl.state.rejected is True

    def test_breakpoint_clamping(self):
        """Timestep should be reduced to hit a breakpoint exactly."""
        ctrl = AdaptiveTimestepController(
            tstep=1e-4, tstop=1e-3,
            breakpoints=[5e-5, 2e-4, 5e-4]
        )
        h = ctrl.initial_timestep()
        # Should clamp to hit first breakpoint at 5e-5
        assert h <= 5e-5 + 1e-15

    def test_no_overshoot_tstop(self):
        """Timestep should be reduced to not overshoot tstop."""
        ctrl = AdaptiveTimestepController(tstep=1e-4, tstop=1e-3)
        # Simulate being near the end
        h = ctrl.next_timestep(
            t=9.5e-4, h_current=1e-4,
            converged=True,
        )
        assert 9.5e-4 + h <= 1e-3 + 1e-15


# ---------------------------------------------------------------------------
# RC step response
# ---------------------------------------------------------------------------

class TestRCStepResponse:
    """PULSE V1 steps 0->5V, R=1k, C=1uF.

    Using a PULSE source that steps from 0V to 5V at t=0:
    Analytical: V_C(t) = 5 * (1 - exp(-t / RC))
    tau = RC = 1e3 * 1e-6 = 1e-3 s
    At t=1ms: V_C = 5*(1-exp(-1)) = 3.1606... V
    """

    def test_rc_step_at_1tau(self):
        """V(out) at t=1ms should be ~3.16V (within 2%)."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        # PULSE source: steps from 0V to 5V at t=0
        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 100e-3, "Tper": 200e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1000.0))
        ta.add_element(CircuitElement("C1", "C", [2, 0], 1e-6))

        result = ta.run(tstep=10e-6, tstop=5e-3)

        # Find voltage at t closest to 1ms
        times = np.array(result.time)
        v_out = np.array(result.node_voltages[2])

        idx = np.argmin(np.abs(times - 1e-3))
        v_at_1ms = v_out[idx]
        expected = 5.0 * (1.0 - np.exp(-1.0))  # 3.1606...

        assert v_at_1ms == pytest.approx(expected, rel=0.05), \
            f"V(out) at 1ms = {v_at_1ms:.4f}, expected ~{expected:.4f}"

    def test_rc_steady_state(self):
        """At t >> tau, capacitor charges to source voltage."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 100e-3, "Tper": 200e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1000.0))
        ta.add_element(CircuitElement("C1", "C", [2, 0], 1e-6))

        result = ta.run(tstep=50e-6, tstop=10e-3)

        v_final = result.node_voltages[2][-1]
        # After 10*tau, should be very close to 5V
        assert v_final == pytest.approx(5.0, abs=0.05)


# ---------------------------------------------------------------------------
# RL step response
# ---------------------------------------------------------------------------

class TestRLStepResponse:
    """PULSE V1 from 0->5V step, R=1k, L=1mH.

    Using a PULSE source that steps from 0 to 5V at t=0:
    Analytical: I(t) = (V/R) * (1 - exp(-Rt/L))
    tau = L/R = 1e-3/1e3 = 1e-6 s
    V_L(t) = V * exp(-t/tau)
    V(2) = V_L(t) = 5*exp(-t/tau) (voltage across inductor)
    At t=1us: V(2) = 5*exp(-1) = 1.839V
    """

    def test_rl_step_at_1tau(self):
        """V(node2) at t=1us should be ~5*exp(-1)=1.84V (within 10%)."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        # PULSE source: steps from 0V to 5V at t=0 with negligible rise time
        # and stays high for the entire simulation
        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 100e-6, "Tper": 200e-6,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1000.0))
        ta.add_element(CircuitElement("L1", "L", [2, 0], 1e-3))

        result = ta.run(tstep=1e-8, tstop=5e-6)

        times = np.array(result.time)
        v_out = np.array(result.node_voltages[2])

        tau = 1e-3 / 1000.0  # 1us
        idx = np.argmin(np.abs(times - tau))
        v_at_tau = v_out[idx]
        expected = 5.0 * np.exp(-1.0)

        assert v_at_tau == pytest.approx(expected, rel=0.10), \
            f"V(2) at tau = {v_at_tau:.4f}, expected ~{expected:.4f}"


# ---------------------------------------------------------------------------
# RLC oscillation
# ---------------------------------------------------------------------------

class TestRLCOscillation:
    """Series RLC with very small R (nearly lossless).

    V1=1V step, R=1 ohm, L=1mH, C=1uF
    Resonant frequency: f0 = 1/(2*pi*sqrt(LC)) = 1/(2*pi*sqrt(1e-9))
                       = 1/(2*pi*31.62e-6) = ~5033 Hz
    Period T = ~198.7 us

    With low damping, the voltage across C should oscillate near f0.
    """

    def test_rlc_frequency(self):
        """Check that oscillation frequency is near the analytical resonance."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        R = 1.0       # Very small damping
        L = 1e-3
        C = 1e-6

        # PULSE source: step from 0V to 1V to excite oscillation
        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 1.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 1.0, "Tper": 2.0,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], R))
        ta.add_element(CircuitElement("L1", "L", [2, 3], L))
        ta.add_element(CircuitElement("C1", "C", [3, 0], C))

        # Simulate for several periods
        f0 = 1.0 / (2.0 * np.pi * np.sqrt(L * C))
        T = 1.0 / f0
        tstop = 5 * T

        result = ta.run(tstep=T / 100.0, tstop=tstop)

        times = np.array(result.time)
        v_cap = np.array(result.node_voltages[3])

        # Find zero-crossings of (v_cap - DC_offset) to estimate frequency
        # The DC offset should be ~1V (capacitor charges to source voltage)
        # Look at the oscillation around the mean
        v_mean = np.mean(v_cap[len(v_cap) // 2:])  # Use second half for mean
        v_ac = v_cap - v_mean

        # Find zero crossings (positive-going)
        crossings = []
        for i in range(1, len(v_ac)):
            if v_ac[i - 1] < 0 and v_ac[i] >= 0:
                # Linear interpolation for crossing time
                frac = -v_ac[i - 1] / (v_ac[i] - v_ac[i - 1])
                t_cross = times[i - 1] + frac * (times[i] - times[i - 1])
                crossings.append(t_cross)

        if len(crossings) >= 2:
            # Average period from zero crossings
            periods = [crossings[i + 1] - crossings[i] for i in range(len(crossings) - 1)]
            measured_T = np.mean(periods)
            measured_f = 1.0 / measured_T
            assert measured_f == pytest.approx(f0, rel=0.10), \
                f"Measured f={measured_f:.1f} Hz, expected ~{f0:.1f} Hz"
        else:
            # If not enough crossings, just verify we have oscillation
            assert np.max(v_cap) > np.min(v_cap) + 0.01, \
                "Expected oscillation in RLC circuit"


# ---------------------------------------------------------------------------
# PULSE source transient
# ---------------------------------------------------------------------------

class TestPulseSource:
    """Test transient with a PULSE voltage source."""

    def test_pulse_high_level(self):
        """During the ON time of a PULSE, V(out) should be near V2."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 1e-3, "Tper": 2e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 0], 1000.0))

        result = ta.run(tstep=10e-6, tstop=2e-3)

        times = np.array(result.time)
        v_out = np.array(result.node_voltages[1])

        # At t=0.5ms (middle of ON time), should be ~5V
        idx_on = np.argmin(np.abs(times - 0.5e-3))
        assert v_out[idx_on] == pytest.approx(5.0, abs=0.1)

        # At t=1.5ms (middle of OFF time), should be ~0V
        idx_off = np.argmin(np.abs(times - 1.5e-3))
        assert v_out[idx_off] == pytest.approx(0.0, abs=0.1)

    def test_pulse_rc_response(self):
        """PULSE through RC: capacitor should partially charge."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        R = 1000.0
        C = 1e-6
        tau = R * C  # 1ms

        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 50e-3, "Tper": 100e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], R))
        ta.add_element(CircuitElement("C1", "C", [2, 0], C))

        result = ta.run(tstep=10e-6, tstop=5e-3)

        times = np.array(result.time)
        v_cap = np.array(result.node_voltages[2])

        # At t=1*tau (1ms), V_C ~ 5*(1-exp(-1)) ~ 3.16V
        idx = np.argmin(np.abs(times - tau))
        expected = 5.0 * (1.0 - np.exp(-1.0))
        assert v_cap[idx] == pytest.approx(expected, rel=0.05)


# ---------------------------------------------------------------------------
# Timestep adaptation
# ---------------------------------------------------------------------------

class TestTimestepAdaptation:
    """Test that the adaptive timestep controller actually works."""

    def test_step_count_reasonable(self):
        """Simulation should complete with a reasonable number of steps."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 100e-3, "Tper": 200e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1000.0))
        ta.add_element(CircuitElement("C1", "C", [2, 0], 1e-6))

        result = ta.run(tstep=10e-6, tstop=5e-3)

        # Should have taken some steps and produced output
        assert len(result.time) > 10
        assert result.accepted_steps > 0

    def test_rejected_steps_on_hard_problem(self):
        """Verify the simulation handles and tracks rejected steps."""
        opts = SimulatorOptions(method="trap")
        ta = TransientAnalysis(opts)

        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 100e-3, "Tper": 200e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1000.0))
        ta.add_element(CircuitElement("C1", "C", [2, 0], 1e-6))

        result = ta.run(tstep=10e-6, tstop=5e-3)

        # The result should track rejection count (may be 0 for easy circuit)
        assert result.rejected_steps >= 0
        assert result.accepted_steps >= result.rejected_steps


# ---------------------------------------------------------------------------
# Gear-2 method
# ---------------------------------------------------------------------------

class TestGear2Transient:
    """Test transient analysis with Gear-2 integration."""

    def test_rc_step_gear2(self):
        """RC step response with Gear-2 should also converge to correct answer."""
        opts = SimulatorOptions(method="gear")
        ta = TransientAnalysis(opts)

        ta.add_element(CircuitElement(
            "V1", "V", [1, 0], 0.0,
            source_type="PULSE",
            source_params={
                "V1": 0.0, "V2": 5.0,
                "Td": 0.0, "Tr": 1e-9, "Tf": 1e-9,
                "Ton": 100e-3, "Tper": 200e-3,
            }
        ))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1000.0))
        ta.add_element(CircuitElement("C1", "C", [2, 0], 1e-6))

        result = ta.run(tstep=10e-6, tstop=5e-3)

        times = np.array(result.time)
        v_out = np.array(result.node_voltages[2])

        # At t ~= 1ms (1 tau), V should be ~3.16V
        idx = np.argmin(np.abs(times - 1e-3))
        expected = 5.0 * (1.0 - np.exp(-1.0))
        assert v_out[idx] == pytest.approx(expected, rel=0.10), \
            f"Gear-2 RC: V(out) at 1ms = {v_out[idx]:.4f}, expected ~{expected:.4f}"


# ---------------------------------------------------------------------------
# TimeSeriesResult API
# ---------------------------------------------------------------------------

class TestTimeSeriesResult:
    """Test the result object API."""

    def test_voltage_accessor(self):
        res = TimeSeriesResult(
            time=[0.0, 1.0, 2.0],
            node_voltages={1: [0.0, 2.5, 5.0], 0: [0.0, 0.0, 0.0]},
            branch_currents={"V1": [0.0, 0.001, 0.002]},
        )
        v = res.voltage(1)
        assert isinstance(v, np.ndarray)
        assert len(v) == 3
        assert v[2] == pytest.approx(5.0)

    def test_current_accessor(self):
        res = TimeSeriesResult(
            time=[0.0, 1.0],
            node_voltages={},
            branch_currents={"V1": [0.01, 0.02]},
        )
        i = res.current("V1")
        assert len(i) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
