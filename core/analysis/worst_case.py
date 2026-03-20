"""Worst Case Analysis Module.

Sets all toleranced components to their extreme values (min/max)
systematically to find worst-case circuit performance.

Supports:
- EVA (Extreme Value Analysis): all components at min or max
- RSS (Root Sum of Squares): statistical worst case
- Sensitivity-weighted worst case

Reference: SRD REQ-ANA-014 (Worst case analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass, field
from typing import Optional, Callable
import itertools


@dataclass
class TolerancedComponent:
    """A component with min/max tolerance bounds."""
    name: str
    nominal: float
    tolerance: float = 0.05  # Fractional (e.g., 0.05 = 5%)

    @property
    def min_value(self) -> float:
        return self.nominal * (1.0 - self.tolerance)

    @property
    def max_value(self) -> float:
        return self.nominal * (1.0 + self.tolerance)


@dataclass
class WorstCaseResult:
    """Result of worst case analysis."""
    nominal_output: float
    worst_case_min: float
    worst_case_max: float
    worst_min_config: dict[str, float]  # Component values at worst-case min
    worst_max_config: dict[str, float]  # Component values at worst-case max
    rss_min: float                       # RSS-based worst case min
    rss_max: float                       # RSS-based worst case max
    all_corners: list[dict]              # All evaluated corner results
    sensitivities: dict[str, float]      # Component sensitivities


def run_worst_case(
    eval_func: Callable[[dict[str, float]], float],
    components: list[TolerancedComponent],
    max_corners: int = 4096,
) -> WorstCaseResult:
    """Run worst case analysis with EVA and RSS methods.

    For N components, evaluates up to 2^N corner combinations (EVA).
    Falls back to sensitivity-based estimation if 2^N > max_corners.

    Args:
        eval_func: Function taking {name: value} -> scalar output.
        components: List of toleranced components.
        max_corners: Maximum number of corner evaluations.

    Returns:
        WorstCaseResult.
    """
    n = len(components)

    # Nominal evaluation
    nominal_vals = {c.name: c.nominal for c in components}
    nominal_output = eval_func(nominal_vals)

    # Compute sensitivities (partial derivatives via finite difference)
    sensitivities = {}
    for comp in components:
        delta = comp.nominal * comp.tolerance
        if delta == 0:
            sensitivities[comp.name] = 0.0
            continue

        vals_plus = dict(nominal_vals)
        vals_plus[comp.name] = comp.nominal + delta
        out_plus = eval_func(vals_plus)

        vals_minus = dict(nominal_vals)
        vals_minus[comp.name] = comp.nominal - delta
        out_minus = eval_func(vals_minus)

        sensitivities[comp.name] = (out_plus - out_minus) / (2.0 * delta)

    # RSS worst case
    rss_delta = np.sqrt(sum(
        (sensitivities[c.name] * c.nominal * c.tolerance) ** 2
        for c in components
    ))
    rss_min = nominal_output - rss_delta
    rss_max = nominal_output + rss_delta

    # EVA: enumerate all corners if feasible
    all_corners = []
    worst_min = nominal_output
    worst_max = nominal_output
    worst_min_config = dict(nominal_vals)
    worst_max_config = dict(nominal_vals)

    n_corners = 2 ** n
    if n_corners <= max_corners:
        # Full EVA
        for bits in range(n_corners):
            corner_vals = {}
            for j, comp in enumerate(components):
                if bits & (1 << j):
                    corner_vals[comp.name] = comp.max_value
                else:
                    corner_vals[comp.name] = comp.min_value

            output = eval_func(corner_vals)
            all_corners.append({"values": corner_vals, "output": output})

            if output < worst_min:
                worst_min = output
                worst_min_config = dict(corner_vals)
            if output > worst_max:
                worst_max = output
                worst_max_config = dict(corner_vals)
    else:
        # Sensitivity-based EVA: set each component to the extreme that
        # pushes the output in the worst direction
        # For worst-case min: set components with positive sensitivity to min, negative to max
        min_config = {}
        max_config = {}
        for comp in components:
            s = sensitivities[comp.name]
            if s >= 0:
                min_config[comp.name] = comp.min_value
                max_config[comp.name] = comp.max_value
            else:
                min_config[comp.name] = comp.max_value
                max_config[comp.name] = comp.min_value

        worst_min = eval_func(min_config)
        worst_max = eval_func(max_config)
        worst_min_config = min_config
        worst_max_config = max_config
        all_corners.append({"values": min_config, "output": worst_min})
        all_corners.append({"values": max_config, "output": worst_max})

    return WorstCaseResult(
        nominal_output=nominal_output,
        worst_case_min=worst_min,
        worst_case_max=worst_max,
        worst_min_config=worst_min_config,
        worst_max_config=worst_max_config,
        rss_min=rss_min,
        rss_max=rss_max,
        all_corners=all_corners,
        sensitivities=sensitivities,
    )
