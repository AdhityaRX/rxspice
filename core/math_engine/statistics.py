"""Monte Carlo Distribution Functions.

Provides statistical distribution functions for Monte Carlo analysis:
- mc(nominal, tolerance): Uniform distribution
- gauss(sigma): Gaussian distribution
- flat(x): Uniform in [-x, +x]

Reference: SRD REQ-ANA-008 (Monte Carlo analysis)
"""

import numpy as np
from typing import Optional

# Module-level RNG for reproducibility
_rng: np.random.Generator = np.random.default_rng()


def set_seed(seed: int) -> None:
    """Set random seed for reproducible Monte Carlo runs."""
    global _rng
    _rng = np.random.default_rng(seed)


def get_rng() -> np.random.Generator:
    """Get the current random number generator."""
    return _rng


def mc(nominal: float, tolerance: float) -> float:
    """Uniform distribution for component tolerance.

    Returns a value uniformly distributed in:
        [nominal * (1 - tolerance), nominal * (1 + tolerance)]

    Args:
        nominal: Nominal component value.
        tolerance: Fractional tolerance (e.g., 0.05 for 5%).

    Returns:
        Randomized value within tolerance.
    """
    low = nominal * (1.0 - tolerance)
    high = nominal * (1.0 + tolerance)
    return float(_rng.uniform(low, high))


def gauss(sigma: float, mean: float = 0.0) -> float:
    """Gaussian (normal) distribution.

    Args:
        sigma: Standard deviation.
        mean: Mean value (default 0).

    Returns:
        Random value from N(mean, sigma^2).
    """
    return float(_rng.normal(mean, sigma))


def flat(x: float) -> float:
    """Uniform distribution in [-x, +x].

    Args:
        x: Half-range.

    Returns:
        Random value uniformly in [-x, +x].
    """
    return float(_rng.uniform(-x, x))


def mc_array(nominal: float, tolerance: float, n: int) -> np.ndarray:
    """Generate array of n Monte Carlo samples."""
    low = nominal * (1.0 - tolerance)
    high = nominal * (1.0 + tolerance)
    return _rng.uniform(low, high, size=n)


def gauss_array(sigma: float, n: int, mean: float = 0.0) -> np.ndarray:
    """Generate array of n Gaussian samples."""
    return _rng.normal(mean, sigma, size=n)


def flat_array(x: float, n: int) -> np.ndarray:
    """Generate array of n flat distribution samples."""
    return _rng.uniform(-x, x, size=n)
