"""Temperature Sweep Analysis Module.

Sweeps temperature across a range and re-evaluates temperature-dependent
device models at each point, running the circuit simulation.

Reference: SRD REQ-ANA-013 (Temperature sweep)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass, field
from typing import Optional, Callable, Any


@dataclass
class TemperatureResult:
    """Result of temperature sweep analysis."""
    temperatures: NDArray               # Celsius
    outputs: dict[str, NDArray]         # output_name -> array of values at each temp
    temp_coefficients: dict[str, float] # output_name -> linear temp coefficient (per degC)


@dataclass
class TempDependentComponent:
    """A component with temperature-dependent value."""
    name: str
    nominal_value: float
    tnom: float = 27.0        # Nominal temperature (C)
    tc1: float = 0.0          # Linear temp coefficient
    tc2: float = 0.0          # Quadratic temp coefficient

    def value_at_temp(self, temp_celsius: float) -> float:
        """Compute component value at given temperature.

        V(T) = V(Tnom) * (1 + TC1*(T-Tnom) + TC2*(T-Tnom)^2)
        """
        dt = temp_celsius - self.tnom
        return self.nominal_value * (1.0 + self.tc1 * dt + self.tc2 * dt * dt)


def run_temperature_sweep(
    eval_func: Callable[[float, dict[str, float]], dict[str, float]],
    components: list[TempDependentComponent],
    temp_start: float = -40.0,
    temp_stop: float = 125.0,
    temp_step: float = 5.0,
    output_names: Optional[list[str]] = None,
) -> TemperatureResult:
    """Sweep temperature and evaluate the circuit at each point.

    Args:
        eval_func: Callable(temp_celsius, component_values) -> {output_name: value}.
            Runs the circuit simulation at the given temperature with
            the temperature-adjusted component values.
        components: List of temperature-dependent components.
        temp_start: Starting temperature in Celsius.
        temp_stop: Ending temperature in Celsius.
        temp_step: Temperature step in Celsius.
        output_names: Expected output names (auto-detected from first run if None).

    Returns:
        TemperatureResult with outputs at each temperature.
    """
    temperatures = np.arange(temp_start, temp_stop + temp_step / 2, temp_step)
    n_temps = len(temperatures)

    # Run first temperature to discover output names
    first_comp_vals = {c.name: c.value_at_temp(temperatures[0]) for c in components}
    first_result = eval_func(temperatures[0], first_comp_vals)

    if output_names is None:
        output_names = list(first_result.keys())

    outputs: dict[str, list[float]] = {name: [] for name in output_names}
    for name in output_names:
        outputs[name].append(first_result.get(name, 0.0))

    # Run remaining temperatures
    for i in range(1, n_temps):
        temp = temperatures[i]
        comp_vals = {c.name: c.value_at_temp(temp) for c in components}
        result = eval_func(temp, comp_vals)
        for name in output_names:
            outputs[name].append(result.get(name, 0.0))

    # Convert to arrays
    output_arrays = {name: np.array(vals) for name, vals in outputs.items()}

    # Compute linear temperature coefficients via least-squares fit
    temp_coefficients = {}
    for name, values in output_arrays.items():
        if len(temperatures) >= 2 and np.ptp(values) > 0:
            coeffs = np.polyfit(temperatures, values, 1)
            # TC = slope / value_at_tnom
            nominal_val = np.interp(27.0, temperatures, values)
            if abs(nominal_val) > 1e-30:
                temp_coefficients[name] = float(coeffs[0] / nominal_val)
            else:
                temp_coefficients[name] = float(coeffs[0])
        else:
            temp_coefficients[name] = 0.0

    return TemperatureResult(
        temperatures=temperatures,
        outputs=output_arrays,
        temp_coefficients=temp_coefficients,
    )


def compute_temp_derating(
    nominal_value: float,
    temp_celsius: float,
    tc1: float = 0.0,
    tc2: float = 0.0,
    tnom: float = 27.0,
) -> float:
    """Compute temperature-derated value for a single component.

    Args:
        nominal_value: Value at nominal temperature.
        temp_celsius: Operating temperature in Celsius.
        tc1: Linear temperature coefficient (1/C).
        tc2: Quadratic temperature coefficient (1/C^2).
        tnom: Nominal temperature in Celsius.

    Returns:
        Temperature-adjusted value.
    """
    dt = temp_celsius - tnom
    return nominal_value * (1.0 + tc1 * dt + tc2 * dt * dt)
