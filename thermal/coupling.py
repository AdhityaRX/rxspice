"""Bidirectional Electro-Thermal Coupling.

Coordinates SPICE circuit simulation and thermal simulation:
    1. SPICE solver computes power dissipation P(t) from circuit currents/voltages.
    2. Thermal solver computes junction temperature T(t) from P(t).
    3. Temperature-dependent device models are updated with new T(t).
    4. Iterate until temperature converges within tolerance.
"""

import numpy as np
from typing import Callable, Optional, Dict, Any, Tuple

from thermal.thermal_network import ThermalNetwork
from thermal.thermal_solver import ThermalSolver, ThermalResult


class DeviceModel:
    """Temperature-dependent device model interface.

    Provides power dissipation as a function of temperature,
    modeling how device characteristics change with temperature.
    """

    def __init__(self, name: str, power_func: Callable[[float], float],
                 nominal_power: float = 1.0):
        """
        Parameters:
            name: Device identifier.
            power_func: Callable that takes temperature (C) and returns
                        power dissipation (W).
            nominal_power: Nominal power dissipation at reference temperature (W).
        """
        self.name = name
        self.power_func = power_func
        self.nominal_power = nominal_power

    def get_power(self, temperature: float) -> float:
        """Get power dissipation at the given temperature."""
        return self.power_func(temperature)


class SpiceSolverInterface:
    """Interface to a SPICE-like circuit solver for co-simulation.

    This can wrap a real SPICE solver or provide a simplified model
    for thermal-only analysis.
    """

    def __init__(self):
        self.devices: Dict[str, DeviceModel] = {}

    def add_device(self, device: DeviceModel):
        """Register a temperature-dependent device."""
        self.devices[device.name] = device

    def compute_power(self, temperatures: Dict[str, float]) -> Dict[str, float]:
        """Compute power dissipation for all devices given their temperatures.

        Parameters:
            temperatures: Dict mapping device name to junction temperature.

        Returns:
            Dict mapping device name to power dissipation (W).
        """
        powers = {}
        for name, device in self.devices.items():
            T = temperatures.get(name, 25.0)
            powers[name] = device.get_power(T)
        return powers


class CouplingResult:
    """Result of an electro-thermal co-simulation.

    Attributes:
        converged: Whether the simulation converged within tolerance.
        iterations: Number of coupling iterations performed.
        final_temperatures: Dict of node name -> final temperature.
        final_powers: Dict of device name -> final power dissipation.
        temperature_history: List of temperature dicts per iteration.
        thermal_result: The final ThermalResult from transient simulation (if any).
        max_temperature_change: Maximum temperature change in final iteration.
    """

    def __init__(self):
        self.converged = False
        self.iterations = 0
        self.final_temperatures: Dict[str, float] = {}
        self.final_powers: Dict[str, float] = {}
        self.temperature_history: list = []
        self.thermal_result: Optional[ThermalResult] = None
        self.max_temperature_change = float('inf')


class ThermalCoupler:
    """Coordinates bidirectional electro-thermal co-simulation.

    Iteration loop:
        1. Get power from SPICE solver at current temperature.
        2. Run thermal solver to get new temperatures.
        3. Check convergence (max |delta_T| < tolerance).
        4. If not converged, update device models and repeat.

    Supports both steady-state and transient coupling.
    """

    def __init__(self, network: ThermalNetwork,
                 spice_interface: SpiceSolverInterface,
                 tolerance: float = 0.1,
                 max_iterations: int = 50):
        """
        Parameters:
            network: The thermal network to simulate.
            spice_interface: SPICE solver providing power dissipation.
            tolerance: Convergence tolerance in degrees C.
            max_iterations: Maximum coupling iterations.
        """
        self.network = network
        self.spice = spice_interface
        self.thermal_solver = ThermalSolver(network)
        self.tolerance = tolerance
        self.max_iterations = max_iterations

    def solve_steady_state(self, node_device_map: Optional[Dict[str, str]] = None
                           ) -> CouplingResult:
        """Solve coupled steady-state thermal problem.

        Iterates between SPICE power computation and thermal steady state
        until temperature converges.

        Parameters:
            node_device_map: Mapping from thermal node name to device name.
                            If None, assumes 1:1 mapping (node name == device name).

        Returns:
            CouplingResult with convergence info and final state.
        """
        result = CouplingResult()
        n_nodes = self.network.num_nodes

        if node_device_map is None:
            node_device_map = {node.name: node.name
                               for node in self.network.nodes
                               if node.name in self.spice.devices}

        # Initialize temperatures
        T_current = self.network.get_temperatures()

        for iteration in range(self.max_iterations):
            # Step 1: Get current temperatures for devices
            temperatures = {}
            for node_name, device_name in node_device_map.items():
                idx = self.network._node_map[node_name]
                temperatures[device_name] = T_current[idx]

            # Step 2: Compute power from SPICE
            powers = self.spice.compute_power(temperatures)
            result.temperature_history.append(
                {name: T_current[self.network._node_map[name]]
                 for name in node_device_map}
            )

            # Step 3: Build power vector for thermal solver
            P = np.zeros(n_nodes)
            for node_name, device_name in node_device_map.items():
                idx = self.network._node_map[node_name]
                P[idx] = powers.get(device_name, 0.0)

            # Step 4: Solve thermal steady state
            T_new = self.thermal_solver.compute_steady_state(P)

            # Step 5: Check convergence
            max_change = np.max(np.abs(T_new - T_current))
            result.max_temperature_change = max_change

            T_current = T_new.copy()
            result.iterations = iteration + 1

            if max_change < self.tolerance:
                result.converged = True
                break

        # Store final results
        for node_name in node_device_map:
            idx = self.network._node_map[node_name]
            result.final_temperatures[node_name] = T_current[idx]

        result.final_powers = self.spice.compute_power(
            {dev: result.final_temperatures.get(node, 25.0)
             for node, dev in node_device_map.items()}
        )

        return result

    def solve_transient(self, t_end: float, dt: float,
                        node_device_map: Optional[Dict[str, str]] = None,
                        coupling_interval: Optional[float] = None
                        ) -> CouplingResult:
        """Solve coupled transient thermal problem.

        For each coupling interval:
            1. Compute power from current temperatures.
            2. Run thermal transient for one coupling interval.
            3. Check convergence of temperature update.

        Parameters:
            t_end: End time (s).
            dt: Thermal solver time step (s).
            node_device_map: Mapping from thermal node name to device name.
            coupling_interval: Time between SPICE-thermal coupling updates.
                              If None, uses dt (couple every timestep).

        Returns:
            CouplingResult with final thermal result.
        """
        result = CouplingResult()
        n_nodes = self.network.num_nodes

        if node_device_map is None:
            node_device_map = {node.name: node.name
                               for node in self.network.nodes
                               if node.name in self.spice.devices}

        if coupling_interval is None:
            coupling_interval = dt

        # Build power function that queries SPICE at each coupling point
        current_power = np.zeros(n_nodes)

        def power_func(t):
            return current_power.copy()

        # Initialize
        T_current = self.network.get_temperatures()

        # Run simulation in coupling intervals
        t = 0.0
        all_times = [0.0]
        all_temps = [T_current.copy()]

        iteration = 0
        while t < t_end - dt * 0.5:
            t_next = min(t + coupling_interval, t_end)
            segment_dt = t_next - t

            if segment_dt < dt * 0.5:
                break

            # Get power from SPICE at current temperature
            temperatures = {}
            for node_name, device_name in node_device_map.items():
                idx = self.network._node_map[node_name]
                temperatures[device_name] = T_current[idx]

            powers = self.spice.compute_power(temperatures)

            # Update power vector
            for node_name, device_name in node_device_map.items():
                idx = self.network._node_map[node_name]
                current_power[idx] = powers.get(device_name, 0.0)

            # Run thermal solver for this segment
            segment_result = self.thermal_solver.solve_transient(
                power=current_power, t_end=segment_dt, dt=dt,
                T_initial=T_current
            )

            T_new = segment_result.temperatures[:, -1]
            max_change = np.max(np.abs(T_new - T_current))

            T_current = T_new.copy()
            self.network.set_temperatures(T_current)

            # Store history
            for i in range(1, segment_result.num_timesteps):
                all_times.append(t + segment_result.time[i])
                all_temps.append(segment_result.temperatures[:, i])

            t = t_next
            iteration += 1
            result.max_temperature_change = max_change

        result.iterations = iteration
        result.converged = True  # Transient always runs to completion

        # Build final ThermalResult
        time_arr = np.array(all_times)
        temp_arr = np.column_stack(all_temps) if all_temps else np.zeros((n_nodes, 0))
        node_names = [node.name for node in self.network.nodes]
        P_arr = np.zeros(len(all_times))

        result.thermal_result = ThermalResult(time_arr, temp_arr, node_names, P_arr)

        for node_name in node_device_map:
            idx = self.network._node_map[node_name]
            result.final_temperatures[node_name] = T_current[idx]

        result.final_powers = self.spice.compute_power(
            {dev: result.final_temperatures.get(node, 25.0)
             for node, dev in node_device_map.items()}
        )

        return result
