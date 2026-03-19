"""CircuitForge Pro — Math Engine Module

Numerical mathematics foundation for SPICE circuit simulation.
Provides sparse matrix operations, FFT, interpolation, statistics,
complex math utilities, and Laplace transform engine.
"""

from core.math_engine.sparse_matrix import SparseMatrix
from core.math_engine.complex_math import magnitude_db, phase_deg, polar_to_rect, rect_to_polar
from core.math_engine.fft import compute_fft
from core.math_engine.interpolation import pwl_interpolate
from core.math_engine.statistics import mc, gauss, flat, set_seed
from core.math_engine.laplace import LaplaceTransferFunction

__all__ = [
    "SparseMatrix",
    "magnitude_db", "phase_deg", "polar_to_rect", "rect_to_polar",
    "compute_fft",
    "pwl_interpolate",
    "mc", "gauss", "flat", "set_seed",
    "LaplaceTransferFunction",
]
