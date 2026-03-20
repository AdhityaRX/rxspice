"""Monte Carlo Analysis Module.

Runs N iterations of a circuit simulation with randomized component
values according to specified distributions (mc, gauss, flat).
Collects statistical results: mean, std, min, max, histograms.

Reference: SRD REQ-ANA-008 (Monte Carlo analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass, field
from typing import Optional, Callable, Any

from core.math_engine.statistics import mc, gauss, flat, set_seed, get_rng


@dataclass
class ComponentTolerance:
    """Defines how a component value varies across Monte Carlo runs."""
    name: str
    nominal: float
    distribution: str = "uniform"  # "uniform", "gaussian", "flat"
    tolerance: float = 0.05        # For uniform: fractional (e.g., 0.05 = 5%)
    sigma: float = 0.0             # For gaussian: absolute sigma
    flat_range: float = 0.0        # For flat: half-range

    def sample(self) -> float:
        """Draw a random sample for this component."""
        if self.distribution == "uniform":
            return mc(self.nominal, self.tolerance)
        elif self.distribution == "gaussian":
            sigma = self.sigma if self.sigma > 0 else self.nominal * self.tolerance
            return self.nominal + gauss(sigma)
        elif self.distribution == "flat":
            half = self.flat_range if self.flat_range > 0 else self.nominal * self.tolerance
            return self.nominal + flat(half)
        else:
            raise ValueError(f"Unknown distribution: {self.distribution}")


@dataclass
class MonteCarloResult:
    """Result of Monte Carlo analysis."""
    n_iterations: int
    outputs: NDArray             # Shape (n_iterations,) or (n_iterations, n_outputs)
    mean: NDArray                # Mean of each output
    std: NDArray                 # Standard deviation of each output
    minimum: NDArray             # Min of each output
    maximum: NDArray             # Max of each output
    percentile_5: NDArray        # 5th percentile
    percentile_95: NDArray       # 95th percentile
    histogram_bins: NDArray      # Bin edges for histogram
    histogram_counts: NDArray    # Counts per bin
    component_values: dict[str, NDArray]  # name -> array of sampled values
    output_names: list[str] = field(default_factory=list)


def run_monte_carlo(
    eval_func: Callable[[dict[str, float]], Any],
    tolerances: list[ComponentTolerance],
    n_iterations: int = 1000,
    seed: Optional[int] = None,
    n_bins: int = 50,
    output_names: Optional[list[str]] = None,
) -> MonteCarloResult:
    """Run Monte Carlo analysis.

    Args:
        eval_func: Function that takes a dict of {component_name: value}
            and returns a scalar output or array of outputs.
        tolerances: List of ComponentTolerance defining each varied component.
        n_iterations: Number of Monte Carlo iterations.
        seed: Random seed for reproducibility.
        n_bins: Number of histogram bins.
        output_names: Names of output quantities.

    Returns:
        MonteCarloResult with statistical summary.
    """
    if seed is not None:
        set_seed(seed)

    # Storage for sampled component values
    comp_values: dict[str, list[float]] = {t.name: [] for t in tolerances}

    # Run first iteration to determine output shape
    first_sample = {t.name: t.sample() for t in tolerances}
    for t in tolerances:
        comp_values[t.name].append(first_sample[t.name])

    first_output = eval_func(first_sample)
    first_output_arr = np.atleast_1d(np.asarray(first_output, dtype=float))
    n_outputs = len(first_output_arr)

    outputs = np.zeros((n_iterations, n_outputs))
    outputs[0] = first_output_arr

    # Run remaining iterations
    for i in range(1, n_iterations):
        sample = {}
        for t in tolerances:
            val = t.sample()
            sample[t.name] = val
            comp_values[t.name].append(val)

        result = eval_func(sample)
        outputs[i] = np.atleast_1d(np.asarray(result, dtype=float))

    # Compute statistics
    mean = np.mean(outputs, axis=0)
    std = np.std(outputs, axis=0)
    minimum = np.min(outputs, axis=0)
    maximum = np.max(outputs, axis=0)
    p5 = np.percentile(outputs, 5, axis=0)
    p95 = np.percentile(outputs, 95, axis=0)

    # Histogram (for first output if multi-output)
    hist_counts, hist_bins = np.histogram(outputs[:, 0], bins=n_bins)

    # Convert component value lists to arrays
    comp_arrays = {name: np.array(vals) for name, vals in comp_values.items()}

    # Squeeze outputs if single output
    if n_outputs == 1:
        outputs = outputs.ravel()
        mean = mean.ravel()
        std = std.ravel()
        minimum = minimum.ravel()
        maximum = maximum.ravel()
        p5 = p5.ravel()
        p95 = p95.ravel()

    return MonteCarloResult(
        n_iterations=n_iterations,
        outputs=outputs,
        mean=mean,
        std=std,
        minimum=minimum,
        maximum=maximum,
        percentile_5=p5,
        percentile_95=p95,
        histogram_bins=hist_bins,
        histogram_counts=hist_counts,
        component_values=comp_arrays,
        output_names=output_names or [],
    )


def yield_analysis(
    result: MonteCarloResult,
    spec_min: Optional[float] = None,
    spec_max: Optional[float] = None,
) -> dict[str, float]:
    """Compute yield (pass rate) from Monte Carlo results.

    Args:
        result: MonteCarloResult from run_monte_carlo.
        spec_min: Minimum specification limit.
        spec_max: Maximum specification limit.

    Returns:
        Dict with 'yield_percent', 'n_pass', 'n_fail'.
    """
    outputs = result.outputs.ravel() if result.outputs.ndim > 1 else result.outputs
    n = len(outputs)

    pass_mask = np.ones(n, dtype=bool)
    if spec_min is not None:
        pass_mask &= outputs >= spec_min
    if spec_max is not None:
        pass_mask &= outputs <= spec_max

    n_pass = int(np.sum(pass_mask))
    return {
        "yield_percent": 100.0 * n_pass / n if n > 0 else 0.0,
        "n_pass": n_pass,
        "n_fail": n - n_pass,
    }
