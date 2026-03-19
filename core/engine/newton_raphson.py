"""Newton-Raphson Nonlinear Equation Solver.

Iteratively solves f(v) = 0 for circuits with nonlinear devices.
At each iteration k:
  1. Evaluate residual f(v^k) = G*v^k + i_nonlinear(v^k) - s
  2. Compute Jacobian J(v^k) = G + dI_nonlinear/dV
  3. Solve J * delta_v = -f(v^k)
  4. Update v^(k+1) = v^k + delta_v
  5. Check convergence

Reference: SRD REQ-SIM-002, LTspice Survey Section 3.2
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Protocol, runtime_checkable
from dataclasses import dataclass

from core.math_engine.sparse_matrix import SparseMatrix
from core.options import SimulatorOptions


@runtime_checkable
class NonlinearDevice(Protocol):
    """Protocol for nonlinear device models."""

    def evaluate(self, voltages: NDArray) -> NDArray:
        """Evaluate device currents at given node voltages."""
        ...

    def linearize(self, voltages: NDArray) -> tuple[NDArray, NDArray]:
        """Linearize device around operating point.

        Returns:
            (conductance_matrix_entries, current_source_entries)
        """
        ...

    def stamp_linearized(
        self, matrix: SparseMatrix, rhs: NDArray, voltages: NDArray
    ) -> None:
        """Stamp linearized model into MNA matrix and RHS."""
        ...


@dataclass
class NRResult:
    """Newton-Raphson solver result."""
    converged: bool
    solution: NDArray
    iterations: int
    residual: float
    method: str = "newton-raphson"


class NRSolver:
    """Newton-Raphson iterative nonlinear equation solver."""

    def __init__(self, options: Optional[SimulatorOptions] = None):
        self.options = options or SimulatorOptions()
        self._nonlinear_devices: list[NonlinearDevice] = []

    def add_nonlinear_device(self, device: NonlinearDevice) -> None:
        """Register a nonlinear device for NR iteration."""
        self._nonlinear_devices.append(device)

    def solve(
        self,
        matrix_builder,
        size: int,
        initial_guess: Optional[NDArray] = None,
        max_iter: Optional[int] = None,
        is_transient: bool = False,
    ) -> NRResult:
        """Solve nonlinear system using Newton-Raphson iteration.

        Args:
            matrix_builder: Callable that builds the MNA matrix and RHS
                given current voltages. Returns (SparseMatrix, NDArray).
            size: Size of the solution vector.
            initial_guess: Starting point for iteration.
            max_iter: Override iteration limit.
            is_transient: Use ITL4 limit if True, else ITL1.

        Returns:
            NRResult with converged solution or failure info.
        """
        if max_iter is None:
            max_iter = self.options.itl4 if is_transient else self.options.itl1

        v = initial_guess if initial_guess is not None else np.zeros(size)
        v = v.copy().astype(float)

        reltol = self.options.reltol
        vntol = self.options.vntol
        abstol = self.options.abstol

        for iteration in range(max_iter):
            # Build linearized system at current operating point
            matrix, rhs = matrix_builder(v)

            # Stamp nonlinear devices
            for device in self._nonlinear_devices:
                device.stamp_linearized(matrix, rhs, v)

            # Compute residual: f(v) = A*v - rhs (should be zero at solution)
            residual_vec = matrix.multiply(v) - rhs
            residual = np.max(np.abs(residual_vec))

            # Solve for correction: J * delta_v = -f(v) → delta_v = J^(-1) * (rhs - A*v)
            try:
                delta_v = matrix.solve(rhs) - v
            except Exception:
                return NRResult(
                    converged=False,
                    solution=v,
                    iterations=iteration + 1,
                    residual=float(residual),
                )

            # Voltage limiting for semiconductor devices
            delta_v = self._limit_step(delta_v, v)

            # Update solution
            v_new = v + delta_v

            # Check convergence
            if self._check_convergence(v, v_new, reltol, vntol, abstol):
                return NRResult(
                    converged=True,
                    solution=v_new,
                    iterations=iteration + 1,
                    residual=float(np.max(np.abs(delta_v))),
                )

            v = v_new

        return NRResult(
            converged=False,
            solution=v,
            iterations=max_iter,
            residual=float(np.max(np.abs(residual_vec))) if 'residual_vec' in dir() else float("inf"),
        )

    def _check_convergence(
        self,
        v_old: NDArray,
        v_new: NDArray,
        reltol: float,
        vntol: float,
        abstol: float,
    ) -> bool:
        """Check NR convergence criteria.

        Converged when: |v_new - v_old| < reltol * |v_new| + vntol for ALL nodes.
        """
        delta = np.abs(v_new - v_old)
        threshold = reltol * np.abs(v_new) + vntol
        return bool(np.all(delta < threshold))

    def _limit_step(self, delta_v: NDArray, v: NDArray) -> NDArray:
        """Limit voltage step to prevent divergence.

        Critical for PN junctions where exp(V/Vt) can blow up.
        Limits each step to at most 2*Vt ≈ 52mV.
        """
        vt = 0.026  # Thermal voltage at 300K
        max_step = 10 * vt  # ~260mV max step per iteration

        # Apply limiting
        mask = np.abs(delta_v) > max_step
        if np.any(mask):
            delta_v = delta_v.copy()
            delta_v[mask] = np.sign(delta_v[mask]) * max_step

        return delta_v

    def solve_simple(
        self,
        func,
        jacobian,
        x0: NDArray,
        max_iter: Optional[int] = None,
    ) -> NRResult:
        """Simplified NR solver for standalone nonlinear equations.

        Args:
            func: Function f(x) that should equal zero.
            jacobian: Function J(x) returning the Jacobian matrix.
            x0: Initial guess.
            max_iter: Iteration limit.

        Returns:
            NRResult.
        """
        if max_iter is None:
            max_iter = self.options.itl1

        x = x0.copy().astype(float)
        reltol = self.options.reltol
        vntol = self.options.vntol

        for iteration in range(max_iter):
            f = func(x)
            J = jacobian(x)

            try:
                if isinstance(J, np.ndarray) and J.ndim == 2:
                    delta = np.linalg.solve(J, -f)
                else:
                    # Scalar case
                    delta = -f / J if J != 0 else np.zeros_like(f)
            except np.linalg.LinAlgError:
                return NRResult(False, x, iteration + 1, float(np.max(np.abs(f))))

            x_new = x + delta

            if self._check_convergence(x, x_new, reltol, vntol, 1e-12):
                return NRResult(True, x_new, iteration + 1, float(np.max(np.abs(delta))))

            x = x_new

        return NRResult(False, x, max_iter, float(np.max(np.abs(f))))
