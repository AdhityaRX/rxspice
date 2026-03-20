"""Pole-Zero Analysis Module.

Extracts poles and zeros from a linearized transfer function matrix.
Supports both:
- Direct extraction from Laplace transfer function polynomials
- Numerical extraction from MNA system matrices

Reference: SRD REQ-ANA-016 (Pole-zero analysis)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass
from typing import Optional, Sequence

from core.math_engine.laplace import LaplaceTransferFunction, PoleZeroResult
from core.math_engine.sparse_matrix import SparseMatrix


@dataclass
class PoleZeroAnalysisResult:
    """Extended pole-zero analysis result."""
    poles: NDArray              # Complex pole locations (rad/s)
    zeros: NDArray              # Complex zero locations (rad/s)
    gain: float                 # DC or high-frequency gain
    pole_frequencies_hz: NDArray   # |pole| / (2*pi) in Hz
    zero_frequencies_hz: NDArray   # |zero| / (2*pi) in Hz
    pole_dampings: NDArray      # Damping ratio for each pole
    pole_qs: NDArray            # Quality factor for each complex pole pair
    is_stable: bool             # True if all poles have negative real parts


def analyze_transfer_function(
    numerator: Sequence[float],
    denominator: Sequence[float],
) -> PoleZeroAnalysisResult:
    """Extract poles and zeros from a transfer function H(s) = N(s)/D(s).

    Args:
        numerator: Polynomial coefficients [b_m, ..., b_0] (descending power).
        denominator: Polynomial coefficients [a_n, ..., a_0] (descending power).

    Returns:
        PoleZeroAnalysisResult with poles, zeros, frequencies, and stability.
    """
    tf = LaplaceTransferFunction(numerator, denominator)
    pz = tf.poles_and_zeros()

    return _build_result(pz.poles, pz.zeros, pz.gain)


def analyze_from_poles_zeros(
    poles: Sequence[complex],
    zeros: Sequence[complex],
    gain: float = 1.0,
) -> PoleZeroAnalysisResult:
    """Analyze given pole and zero locations.

    Args:
        poles: Complex pole locations in s-plane (rad/s).
        zeros: Complex zero locations in s-plane (rad/s).
        gain: Overall gain factor.

    Returns:
        PoleZeroAnalysisResult.
    """
    return _build_result(np.array(poles, dtype=complex),
                         np.array(zeros, dtype=complex),
                         gain)


def analyze_from_mna_matrices(
    G: SparseMatrix,
    C: SparseMatrix,
    b: NDArray,
    c: NDArray,
) -> PoleZeroAnalysisResult:
    """Extract poles and zeros from MNA system matrices.

    The circuit transfer function is derived from:
        H(s) = c^T * (G + s*C)^{-1} * b

    Poles are eigenvalues of -C^{-1}*G (if C is invertible),
    or generalized eigenvalues of (G, -C).

    Args:
        G: Conductance matrix (MNA G-matrix).
        C: Dynamic matrix (capacitances/inductances, MNA C-matrix).
        b: Input excitation vector.
        c: Output observation vector.

    Returns:
        PoleZeroAnalysisResult.
    """
    G_dense = G.to_dense()
    C_dense = C.to_dense()
    n = G_dense.shape[0]

    # Compute poles as generalized eigenvalues: G*x = -s*C*x => s = -eig(G, C)
    # Using scipy for generalized eigenvalue problem
    from scipy import linalg

    try:
        eigenvalues = linalg.eigvals(G_dense, -C_dense)
        # Filter out infinite eigenvalues (from singular C)
        finite_mask = np.isfinite(eigenvalues) & (np.abs(eigenvalues) < 1e15)
        poles = eigenvalues[finite_mask]
    except linalg.LinAlgError:
        poles = np.array([], dtype=complex)

    # Compute zeros using the Rosenbrock system matrix method:
    # Zeros are values of s where [G + s*C, b; c^T, 0] is singular
    # For simplicity, compute zeros from the polynomial ratio
    # by evaluating H(s) at many points and finding roots
    zeros = _compute_zeros_numerical(G_dense, C_dense, b, c, poles)

    # Gain: H(0) = c^T * G^{-1} * b
    try:
        gain = float(np.real(c @ np.linalg.solve(G_dense, b)))
    except np.linalg.LinAlgError:
        gain = float("inf")

    return _build_result(poles, zeros, gain)


def _compute_zeros_numerical(
    G: NDArray,
    C: NDArray,
    b: NDArray,
    c: NDArray,
    poles: NDArray,
) -> NDArray:
    """Compute transmission zeros numerically using Rosenbrock system matrix.

    Zeros are values of s where the system matrix
        [G + s*C, b]
        [c^T,     0 ]
    loses rank.
    """
    n = G.shape[0]
    # Build augmented system matrix
    # det([G + s*C, b; c^T, 0]) = 0 at zeros

    # Construct polynomial representation via companion form
    # For small systems, use the eigenvalue approach on the augmented system
    G_aug = np.zeros((n + 1, n + 1), dtype=complex)
    C_aug = np.zeros((n + 1, n + 1), dtype=complex)

    G_aug[:n, :n] = G
    G_aug[:n, n] = b
    G_aug[n, :n] = c

    C_aug[:n, :n] = C
    # C_aug[n, n] = 0 (already zero)

    from scipy import linalg
    try:
        eigenvalues = linalg.eigvals(G_aug, -C_aug)
        finite_mask = np.isfinite(eigenvalues) & (np.abs(eigenvalues) < 1e15)
        zeros_candidates = eigenvalues[finite_mask]

        # Filter: zeros should not coincide with poles
        zeros = []
        for z in zeros_candidates:
            is_pole = any(abs(z - p) < 1e-6 * max(abs(p), 1.0) for p in poles)
            if not is_pole:
                zeros.append(z)
        return np.array(zeros, dtype=complex)
    except linalg.LinAlgError:
        return np.array([], dtype=complex)


def _build_result(
    poles: NDArray,
    zeros: NDArray,
    gain: float,
) -> PoleZeroAnalysisResult:
    """Build PoleZeroAnalysisResult from raw poles and zeros."""
    poles = np.asarray(poles, dtype=complex)
    zeros = np.asarray(zeros, dtype=complex)

    # Frequencies in Hz
    pole_freqs_hz = np.abs(poles) / (2.0 * np.pi) if len(poles) > 0 else np.array([])
    zero_freqs_hz = np.abs(zeros) / (2.0 * np.pi) if len(zeros) > 0 else np.array([])

    # Damping ratios: for a pole at s = sigma + j*omega,
    # damping = -sigma / |s|
    if len(poles) > 0:
        pole_mags = np.abs(poles)
        pole_dampings = np.where(
            pole_mags > 0,
            -np.real(poles) / pole_mags,
            np.zeros_like(pole_mags),
        )
    else:
        pole_dampings = np.array([])

    # Quality factors: Q = 1 / (2 * damping) for complex poles
    if len(pole_dampings) > 0:
        pole_qs = np.where(
            pole_dampings > 0,
            1.0 / (2.0 * pole_dampings),
            np.full_like(pole_dampings, float("inf")),
        )
    else:
        pole_qs = np.array([])

    # Stability: all poles must have negative real parts
    is_stable = bool(np.all(np.real(poles) < 0)) if len(poles) > 0 else True

    return PoleZeroAnalysisResult(
        poles=poles,
        zeros=zeros,
        gain=gain,
        pole_frequencies_hz=pole_freqs_hz,
        zero_frequencies_hz=zero_freqs_hz,
        pole_dampings=pole_dampings,
        pole_qs=pole_qs,
        is_stable=is_stable,
    )
