"""Tests for the Electro-Thermal Co-Simulation Engine.

Verifies thermal network construction, transient simulation,
steady-state analysis, and electro-thermal coupling convergence.
"""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from thermal.thermal_network import (
    ThermalNode,
    ThermalNetwork,
    create_single_node_network,
    create_three_stage_network,
)
from thermal.thermal_solver import ThermalSolver, ThermalResult
from thermal.coupling import (
    ThermalCoupler,
    DeviceModel,
    SpiceSolverInterface,
    CouplingResult,
)


class TestSingleNodeSteadyState:
    """Test single-node thermal network steady-state behavior."""

    def test_steady_state_temperature(self):
        """P=10W, Rth=1.5 C/W, T_amb=25 C -> T_j = 25 + 10*1.5 = 40 C."""
        network = create_single_node_network(R_th=1.5, C_th=0.5, T_ambient=25.0)
        solver = ThermalSolver(network)
        T_ss = solver.compute_steady_state(np.array([10.0]))
        assert T_ss[0] == pytest.approx(40.0, abs=1e-10)

    def test_steady_state_zero_power(self):
        """Zero power -> temperature equals ambient."""
        network = create_single_node_network(R_th=2.0, C_th=1.0, T_ambient=30.0)
        solver = ThermalSolver(network)
        T_ss = solver.compute_steady_state(np.array([0.0]))
        assert T_ss[0] == pytest.approx(30.0, abs=1e-10)

    def test_steady_state_high_power(self):
        """P=50W, Rth=0.5 C/W, T_amb=25 -> T_j = 25 + 50*0.5 = 50 C."""
        network = create_single_node_network(R_th=0.5, C_th=0.1, T_ambient=25.0)
        solver = ThermalSolver(network)
        T_ss = solver.compute_steady_state(np.array([50.0]))
        assert T_ss[0] == pytest.approx(50.0, abs=1e-10)


class TestTransientThermalResponse:
    """Test transient thermal simulation."""

    def test_exponential_approach_to_steady_state(self):
        """Single node: T(t) = T_amb + P*Rth*(1 - exp(-t/tau)).

        With P=10W, Rth=1.5, Cth=0.5, T_amb=25:
        - tau = Rth * Cth = 0.75s
        - T_ss = 40 C
        - T(tau) = 25 + 15*(1 - exp(-1)) ~ 25 + 15*0.6321 = 34.48 C
        """
        R_th = 1.5
        C_th = 0.5
        T_amb = 25.0
        P = 10.0
        tau = R_th * C_th  # 0.75 s

        network = create_single_node_network(R_th=R_th, C_th=C_th, T_ambient=T_amb)
        solver = ThermalSolver(network)

        # Simulate for 5*tau to reach near steady state
        result = solver.solve_transient(
            power=np.array([P]),
            t_end=5 * tau,
            dt=0.001,
            T_initial=np.array([T_amb])
        )

        # Check temperature at t = tau
        tau_idx = np.argmin(np.abs(result.time - tau))
        T_at_tau = result.temperatures[0, tau_idx]
        T_expected_at_tau = T_amb + P * R_th * (1 - np.exp(-1))
        assert T_at_tau == pytest.approx(T_expected_at_tau, abs=0.05)

        # Check final temperature approaches steady state
        T_final = result.temperatures[0, -1]
        T_ss = T_amb + P * R_th
        assert T_final == pytest.approx(T_ss, abs=0.15)

    def test_transient_starts_at_initial_temperature(self):
        """Verify simulation starts at the specified initial temperature."""
        network = create_single_node_network(R_th=1.0, C_th=1.0, T_ambient=25.0)
        solver = ThermalSolver(network)
        T_init = np.array([50.0])
        result = solver.solve_transient(
            power=np.array([0.0]),
            t_end=1.0, dt=0.01,
            T_initial=T_init
        )
        assert result.temperatures[0, 0] == pytest.approx(50.0, abs=1e-10)

    def test_cooling_transient(self):
        """Starting hot with zero power, temperature decays to ambient.

        T(t) = T_amb + (T_init - T_amb) * exp(-t/tau)
        """
        R_th = 2.0
        C_th = 1.0
        T_amb = 25.0
        T_init = 75.0
        tau = R_th * C_th  # 2.0s

        network = create_single_node_network(R_th=R_th, C_th=C_th, T_ambient=T_amb)
        solver = ThermalSolver(network)

        result = solver.solve_transient(
            power=np.array([0.0]),
            t_end=10.0, dt=0.01,
            T_initial=np.array([T_init])
        )

        # Check at t = tau: T = 25 + 50*exp(-1) = 25 + 18.39 = 43.39
        tau_idx = np.argmin(np.abs(result.time - tau))
        T_at_tau = result.temperatures[0, tau_idx]
        T_expected = T_amb + (T_init - T_amb) * np.exp(-1)
        assert T_at_tau == pytest.approx(T_expected, abs=0.1)

        # Final temperature should be near ambient
        assert result.temperatures[0, -1] == pytest.approx(T_amb, abs=0.5)


class TestThermalTimeConstant:
    """Test that thermal time constant tau = Rth * Cth."""

    def test_time_constant_value(self):
        """Verify tau = Rth * Cth by checking 63.2% of steady state at t=tau."""
        R_th = 3.0
        C_th = 2.0
        tau = R_th * C_th  # 6.0s
        T_amb = 25.0
        P = 5.0
        T_ss = T_amb + P * R_th  # 40.0

        network = create_single_node_network(R_th=R_th, C_th=C_th, T_ambient=T_amb)
        solver = ThermalSolver(network)

        result = solver.solve_transient(
            power=np.array([P]),
            t_end=tau * 1.1,  # simulate just past tau
            dt=0.01,
            T_initial=np.array([T_amb])
        )

        # At t=tau, temperature should be 63.2% of the way to steady state
        tau_idx = np.argmin(np.abs(result.time - tau))
        T_at_tau = result.temperatures[0, tau_idx]
        T_expected = T_amb + (T_ss - T_amb) * (1 - np.exp(-1))
        fraction = (T_at_tau - T_amb) / (T_ss - T_amb)
        assert fraction == pytest.approx(1 - np.exp(-1), abs=0.01)

    def test_different_time_constants(self):
        """Two networks with different tau should reach steady state at different rates."""
        T_amb = 25.0
        P = 10.0

        # Fast network: tau = 0.1s
        net_fast = create_single_node_network(R_th=1.0, C_th=0.1, T_ambient=T_amb)
        solver_fast = ThermalSolver(net_fast)

        # Slow network: tau = 10s
        net_slow = create_single_node_network(R_th=1.0, C_th=10.0, T_ambient=T_amb)
        solver_slow = ThermalSolver(net_slow)

        # After 1 second, fast should be near steady state, slow should not
        result_fast = solver_fast.solve_transient(
            power=np.array([P]), t_end=1.0, dt=0.001,
            T_initial=np.array([T_amb])
        )
        result_slow = solver_slow.solve_transient(
            power=np.array([P]), t_end=1.0, dt=0.01,
            T_initial=np.array([T_amb])
        )

        T_ss = T_amb + P * 1.0  # 35.0

        # Fast network should be within 0.1 C of steady state
        assert result_fast.temperatures[0, -1] == pytest.approx(T_ss, abs=0.1)

        # Slow network should be far from steady state (only ~9.5% of the way)
        assert result_slow.temperatures[0, -1] < T_ss - 5.0


class TestMultiNodeNetwork:
    """Test multi-node thermal network (junction -> case -> heatsink -> ambient)."""

    def test_three_stage_steady_state(self):
        """Three-stage network steady state.

        P=10W at junction, R_jc=0.5, R_ch=0.3, R_ha=1.2, T_amb=25
        T_j = T_amb + P * (R_jc + R_ch + R_ha) = 25 + 10*2.0 = 45 C
        T_case = T_amb + P * (R_ch + R_ha) = 25 + 10*1.5 = 40 C
        T_heatsink = T_amb + P * R_ha = 25 + 10*1.2 = 37 C
        """
        network = create_three_stage_network(
            R_jc=0.5, C_j=0.01,
            R_ch=0.3, C_c=0.05,
            R_ha=1.2, C_h=0.5,
            T_ambient=25.0
        )
        solver = ThermalSolver(network)

        # Power only at junction
        P = np.array([10.0, 0.0, 0.0])
        T_ss = solver.compute_steady_state(P)

        assert T_ss[0] == pytest.approx(45.0, abs=0.1)  # junction
        assert T_ss[1] == pytest.approx(40.0, abs=0.1)  # case
        assert T_ss[2] == pytest.approx(37.0, abs=0.1)  # heatsink

    def test_multi_node_temperature_ordering(self):
        """Junction should always be hottest, heatsink coolest."""
        network = create_three_stage_network(
            R_jc=1.0, C_j=0.01,
            R_ch=0.5, C_c=0.05,
            R_ha=2.0, C_h=0.5,
            T_ambient=25.0
        )
        solver = ThermalSolver(network)
        P = np.array([20.0, 0.0, 0.0])
        T_ss = solver.compute_steady_state(P)

        assert T_ss[0] > T_ss[1] > T_ss[2] > 25.0


class TestCouplingConvergence:
    """Test electro-thermal coupling convergence."""

    def test_constant_power_coupling(self):
        """Constant power device should converge in 1 iteration."""
        network = create_single_node_network(R_th=1.5, C_th=0.5, T_ambient=25.0)

        spice = SpiceSolverInterface()
        device = DeviceModel("junction", power_func=lambda T: 10.0)
        spice.add_device(device)

        coupler = ThermalCoupler(network, spice, tolerance=0.1, max_iterations=50)
        result = coupler.solve_steady_state()

        assert result.converged
        assert result.final_temperatures["junction"] == pytest.approx(40.0, abs=0.2)
        assert result.iterations <= 3

    def test_temperature_dependent_power_convergence(self):
        """Device with temperature-dependent power: P(T) = 10 + 0.05*(T-25).

        This models positive thermal coefficient (power increases with temperature).
        Need to iterate to find self-consistent T and P.

        At convergence: T = T_amb + P*Rth, P = 10 + 0.05*(T-25)
        T = 25 + (10 + 0.05*(T-25)) * 1.5
        T = 25 + 15 + 0.075*(T-25)
        T = 40 + 0.075*T - 1.875
        T - 0.075*T = 38.125
        0.925*T = 38.125
        T = 41.216 C
        P = 10 + 0.05*(41.216 - 25) = 10.811 W
        """
        network = create_single_node_network(R_th=1.5, C_th=0.5, T_ambient=25.0)

        spice = SpiceSolverInterface()
        device = DeviceModel(
            "junction",
            power_func=lambda T: 10.0 + 0.05 * (T - 25.0)
        )
        spice.add_device(device)

        coupler = ThermalCoupler(network, spice, tolerance=0.1, max_iterations=50)
        result = coupler.solve_steady_state()

        assert result.converged
        T_expected = 38.125 / 0.925
        assert result.final_temperatures["junction"] == pytest.approx(T_expected, abs=0.2)
        assert result.iterations < 20

    def test_coupling_respects_tolerance(self):
        """Verify convergence check uses the specified tolerance."""
        network = create_single_node_network(R_th=2.0, C_th=1.0, T_ambient=25.0)

        spice = SpiceSolverInterface()
        # Mild temperature dependence
        device = DeviceModel(
            "junction",
            power_func=lambda T: 5.0 + 0.01 * (T - 25.0)
        )
        spice.add_device(device)

        # Tight tolerance
        coupler = ThermalCoupler(network, spice, tolerance=0.01, max_iterations=100)
        result = coupler.solve_steady_state()

        assert result.converged
        assert result.max_temperature_change < 0.01


class TestThermalResult:
    """Test ThermalResult convenience methods."""

    def test_get_temperature_by_name(self):
        """Verify temperature retrieval by node name."""
        network = create_single_node_network(R_th=1.0, C_th=1.0, T_ambient=25.0)
        solver = ThermalSolver(network)
        result = solver.solve_transient(
            power=np.array([10.0]), t_end=1.0, dt=0.1,
            T_initial=np.array([25.0])
        )
        T_junction = result.get_temperature("junction")
        assert len(T_junction) == result.num_timesteps
        assert T_junction[0] == pytest.approx(25.0, abs=1e-10)
        assert T_junction[-1] > 25.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
