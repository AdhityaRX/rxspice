"""Sensitivity Analysis Module.

Perturbs each component by a small delta and measures the output change
to compute sensitivity coefficients dOutput/dParameter.

Supports:
- Absolute sensitivity: dY/dX
- Relative (normalized) sensitivity: (dY/Y) / (dX/X)
- Multi-output sensitivity matrix

Reference: SRD REQ-ANA-015 (Sensitivity analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass, field
from typing import Optional, Callable


@dataclass
class SensitivityComponent:
    """A component to be perturbed for sensitivity analysis."""
    name: str
    nominal: float
    delta_fraction: float = 0.001  # Perturbation as fraction of nominal (0.1%)


@dataclass
class SensitivityResult:
    """Result of sensitivity analysis."""
    components: list[str]
    nominal_output: float
    absolute_sensitivities: dict[str, float]    # dY/dX for each component
    relative_sensitivities: dict[str, float]    # (X/Y)*(dY/dX) — normalized
    ranked_components: list[tuple[str, float]]  # Sorted by |relative sensitivity|


def run_sensitivity(
    eval_func: Callable[[dict[str, float]], float],
    components: list[SensitivityComponent],
    method: str = "central",
) -> SensitivityResult:
    """Run sensitivity analysis by perturbing each component.

    Args:
        eval_func: Function taking {name: value} -> scalar output.
        components: List of components with nominal values.
        method: Differentiation method — "central" or "forward".

    Returns:
        SensitivityResult with absolute and relative sensitivities.
    """
    # Nominal evaluation
    nominal_vals = {c.name: c.nominal for c in components}
    nominal_output = eval_func(nominal_vals)

    absolute_sens = {}
    relative_sens = {}

    for comp in components:
        delta = comp.nominal * comp.delta_fraction
        if abs(delta) < 1e-30:
            absolute_sens[comp.name] = 0.0
            relative_sens[comp.name] = 0.0
            continue

        if method == "central":
            # Central difference: (f(x+h) - f(x-h)) / (2h)
            vals_plus = dict(nominal_vals)
            vals_plus[comp.name] = comp.nominal + delta
            out_plus = eval_func(vals_plus)

            vals_minus = dict(nominal_vals)
            vals_minus[comp.name] = comp.nominal - delta
            out_minus = eval_func(vals_minus)

            dydx = (out_plus - out_minus) / (2.0 * delta)
        else:
            # Forward difference: (f(x+h) - f(x)) / h
            vals_plus = dict(nominal_vals)
            vals_plus[comp.name] = comp.nominal + delta
            out_plus = eval_func(vals_plus)

            dydx = (out_plus - nominal_output) / delta

        absolute_sens[comp.name] = dydx

        # Relative sensitivity: (X/Y) * (dY/dX)
        if abs(nominal_output) > 1e-30:
            relative_sens[comp.name] = (comp.nominal / nominal_output) * dydx
        else:
            relative_sens[comp.name] = 0.0

    # Rank by absolute value of relative sensitivity
    ranked = sorted(
        relative_sens.items(),
        key=lambda item: abs(item[1]),
        reverse=True,
    )

    return SensitivityResult(
        components=[c.name for c in components],
        nominal_output=nominal_output,
        absolute_sensitivities=absolute_sens,
        relative_sensitivities=relative_sens,
        ranked_components=ranked,
    )


def run_multi_output_sensitivity(
    eval_func: Callable[[dict[str, float]], dict[str, float]],
    components: list[SensitivityComponent],
    output_names: Optional[list[str]] = None,
) -> dict[str, SensitivityResult]:
    """Run sensitivity for multiple outputs.

    Args:
        eval_func: Function taking {name: value} -> {output_name: value}.
        components: Components to perturb.
        output_names: Which outputs to analyze (None = all).

    Returns:
        Dict of output_name -> SensitivityResult.
    """
    # Discover outputs from nominal
    nominal_vals = {c.name: c.nominal for c in components}
    nominal_result = eval_func(nominal_vals)

    if output_names is None:
        output_names = list(nominal_result.keys())

    results = {}
    for out_name in output_names:
        def scalar_func(vals, _name=out_name):
            r = eval_func(vals)
            return r[_name]

        results[out_name] = run_sensitivity(scalar_func, components)

    return results
