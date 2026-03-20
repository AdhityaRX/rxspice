"""Transient Thermal Solver.

Solves the thermal differential equation dT/dt = (P - (T-T_amb)/R_th) / C_th
using trapezoidal integration for accuracy and stability.
"""

import numpy as np
from typing import Optional, Tuple, Callable, Union

from thermal.thermal_network import ThermalNetwork


class ThermalResult:
    """Result container for transient thermal simulation.

    Attributes:
        time: Array of time points (s).
        temperatures: 2D array of temperatures, shape (num_nodes, num_timesteps).
        node_names: List of node names corresponding to temperature rows.
        power_profile: Array of power values at each timestep.
    """

    def __init__(self, time: np.ndarray, temperatures: np.ndarray,
                 node_names: list, power_profile: np.ndarray):
        self.time = time
        self.temperatures = temperatures
        self.node_names = node_names
        self.power_profile = power_profile

    @property
    def num_timesteps(self) -> int:
        return len(self.time)

    @property
    def num_nodes(self) -> int:
        return self.temperatures.shape[0]

    def get_temperature(self, node_name: str) -> np.ndarray:
        """Get temperature array for a specific node."""
        idx = self.node_names.index(node_name)
        return self.temperatures[idx]

    def get_final_temperature(self, node_name: str) -> float:
        """Get final temperature for a specific node."""
        idx = self.node_names.index(node_name)
        return self.temperatures[idx, -1]

    def get_max_temperature(self, node_name: str) -> float:
        """Get maximum temperature reached by a specific node."""
        idx = self.node_names.index(node_name)
        return np.max(self.temperatures[idx])


class ThermalSolver:
    """Transient thermal solver using trapezoidal integration.

    Given power dissipation P(t), computes junction temperature T_j(t)
    for a thermal network.

    The trapezoidal rule for the ODE:
        C * dT/dt = f(T, t)
    gives:
        C * (T_{n+1} - T_n) / dt = 0.5 * (f(T_n, t_n) + f(T_{n+1}, t_{n+1}))

    For the single-node case:
        f(T, t) = P(t) - (T - T_amb) / R_th

    This is implicit in T_{n+1}, so we solve:
        T_{n+1} = (T_n + dt/(2*C) * (f_n + P_{n+1} + T_amb/R_th)) / (1 + dt/(2*C*R_th))
    """

    def __init__(self, network: ThermalNetwork):
        self.network = network

    def solve_transient(self, power: Union[np.ndarray, Callable],
                        t_end: float, dt: float,
                        T_initial: Optional[np.ndarray] = None) -> ThermalResult:
        """Solve transient thermal simulation.

        Parameters:
            power: Either a 1D array (constant power per node) or a callable
                   power(t) -> np.ndarray returning power at each node for time t.
            t_end: End time of simulation (s).
            dt: Time step (s).
            T_initial: Initial temperatures. If None, uses current network temperatures.

        Returns:
            ThermalResult with time and temperature arrays.
        """
        n_nodes = self.network.num_nodes
        time = np.arange(0, t_end + dt * 0.5, dt)
        n_steps = len(time)

        # Initialize temperature storage
        T_history = np.zeros((n_nodes, n_steps))
        P_history = np.zeros(n_steps)

        # Initial conditions
        if T_initial is not None:
            T_current = T_initial.copy()
        else:
            T_current = self.network.get_temperatures()

        T_history[:, 0] = T_current

        # Get power function
        if callable(power):
            power_func = power
        else:
            power_array = np.atleast_1d(power)
            if power_array.ndim == 1 and len(power_array) == n_nodes:
                def power_func(t):
                    return power_array
            elif power_array.ndim == 1 and len(power_array) == 1:
                def power_func(t):
                    return np.full(n_nodes, power_array[0])
            else:
                raise ValueError(f"Power array shape {power_array.shape} doesn't match "
                                 f"network with {n_nodes} nodes")

        P_current = power_func(0)
        P_history[0] = np.sum(P_current)

        # Trapezoidal integration
        for step in range(1, n_steps):
            t = time[step]
            P_next = power_func(t)
            P_history[step] = np.sum(P_next)

            T_current = self._trapezoidal_step(
                T_current, P_current, P_next, dt
            )

            T_history[:, step] = T_current
            P_current = P_next

        # Update network temperatures
        self.network.set_temperatures(T_current)

        node_names = [node.name for node in self.network.nodes]
        return ThermalResult(time, T_history, node_names, P_history)

    def _trapezoidal_step(self, T_n: np.ndarray, P_n: np.ndarray,
                          P_next: np.ndarray, dt: float) -> np.ndarray:
        """Perform one trapezoidal integration step.

        For each node i:
            C_i * (T_{n+1,i} - T_{n,i}) / dt =
                0.5 * (f_i(T_n, t_n) + f_i(T_{n+1}, t_{n+1}))

        where f_i = P_i - sum_j((T_i - T_j)/R_ij) - (T_i - T_amb)/R_amb_i

        This is an implicit equation in T_{n+1}. We linearize and solve.
        """
        n = self.network.num_nodes
        T_amb = self.network.T_ambient

        # Compute f(T_n, P_n) = derivative * C (i.e., the net heat flow)
        f_n = self._compute_heat_flow(T_n, P_n)

        # For trapezoidal: need to solve implicit equation
        # C * (T_{n+1} - T_n) / dt = 0.5 * (f_n + f_{n+1})
        # where f_{n+1} depends on T_{n+1}

        # f_i = P_i - sum_j((T_i - T_j)/R_ij) - (T_i - T_amb)/R_amb_i
        # f_i is linear in T, so f_{n+1} = P_{next,i} - G_i @ T_{n+1} + g_i * T_amb
        # where G_i is the conductance row

        # Build system: (C/dt + 0.5*G) @ T_{n+1} = C/dt @ T_n + 0.5*f_n + 0.5*P_next + 0.5*G_amb*T_amb

        C_vec = self.network.build_capacitance_vector()
        G = self._build_full_conductance_matrix()

        # LHS matrix: diag(C/dt) + 0.5 * G
        A = np.diag(C_vec / dt) + 0.5 * G

        # RHS: diag(C/dt) @ T_n + 0.5 * f_n + 0.5 * (P_next + G_amb * T_amb)
        # Note: f_n = P_n - G @ T_n + G_amb * T_amb (where G includes ambient terms)
        # Simpler: rhs = C/dt * T_n + 0.5*f_n + 0.5*P_next + 0.5*ambient_heat_source
        ambient_source = self._get_ambient_source()
        rhs = (C_vec / dt) * T_n + 0.5 * f_n + 0.5 * (P_next + ambient_source)

        T_next = np.linalg.solve(A, rhs)
        return T_next

    def _compute_heat_flow(self, T: np.ndarray, P: np.ndarray) -> np.ndarray:
        """Compute net heat flow at each node: P - heat_loss.

        Returns f_i = P_i - sum_j((T_i - T_j)/R_ij) - (T_i - T_amb)/R_amb_i
        """
        n = self.network.num_nodes
        f = P.copy()

        for i, node in enumerate(self.network.nodes):
            heat_loss = 0.0
            for neighbor, r_th in node.connections:
                j = self.network._node_map[neighbor.name]
                if r_th > 0:
                    heat_loss += (T[i] - T[j]) / r_th

            if node.R_th > 0 and self.network._is_boundary_node(i):
                heat_loss += (T[i] - self.network.T_ambient) / node.R_th

            f[i] -= heat_loss

        return f

    def _build_full_conductance_matrix(self) -> np.ndarray:
        """Build conductance matrix including ambient connections."""
        G = self.network.build_conductance_matrix()

        for i, node in enumerate(self.network.nodes):
            if node.R_th > 0 and self.network._is_boundary_node(i):
                G[i, i] += 1.0 / node.R_th

        return G

    def _get_ambient_source(self) -> np.ndarray:
        """Get ambient heat source vector: G_amb * T_amb for each node."""
        n = self.network.num_nodes
        source = np.zeros(n)

        for i, node in enumerate(self.network.nodes):
            if node.R_th > 0 and self.network._is_boundary_node(i):
                source[i] = self.network.T_ambient / node.R_th

        return source

    def compute_steady_state(self, power: np.ndarray) -> np.ndarray:
        """Compute steady-state temperatures directly.

        At steady state, dT/dt = 0:
            G @ T = P + G_amb * T_amb
        """
        G = self._build_full_conductance_matrix()
        ambient_source = self._get_ambient_source()
        P = np.atleast_1d(power)

        T_ss = np.linalg.solve(G, P + ambient_source)
        self.network.set_temperatures(T_ss)
        return T_ss
