"""Convergence Cascade for DC Operating Point.

When Newton-Raphson fails to converge directly, applies a cascade:
  Stage 1: GMIN Stepping — add gmin across PN junctions, reduce by 10x
  Stage 2: Source Stepping — scale sources from 0 to 100%
  Stage 3: Pseudo-Transient — add virtual caps, run short transient

Reference: SRD Section 4.4, LTspice Survey Section 3.7
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Callable
from dataclasses import dataclass
import logging

from core.math_engine.sparse_matrix import SparseMatrix
from core.engine.newton_raphson import NRSolver, NRResult
from core.options import SimulatorOptions

logger = logging.getLogger(__name__)


@dataclass
class ConvergenceResult:
    """Result of convergence cascade."""
    converged: bool
    solution: NDArray
    method_used: str  # "direct", "gmin_stepping", "source_stepping", "pseudo_transient"
    total_iterations: int
    stages_attempted: list[str]


class ConvergenceCascade:
    """Implements the convergence cascade for difficult DC operating points."""

    def __init__(self, options: Optional[SimulatorOptions] = None):
        self.options = options or SimulatorOptions()
        self.nr_solver = NRSolver(self.options)

    def solve(
        self,
        matrix_builder: Callable,
        size: int,
        initial_guess: Optional[NDArray] = None,
        nonlinear_devices: Optional[list] = None,
        source_values: Optional[dict] = None,
    ) -> ConvergenceResult:
        """Attempt to find DC operating point using convergence cascade.

        Args:
            matrix_builder: Builds MNA matrix/RHS given voltages and optional
                gmin and source_scale parameters.
            size: Solution vector size.
            initial_guess: Starting point.
            nonlinear_devices: List of nonlinear devices.
            source_values: Dict of source names to values (for source stepping).

        Returns:
            ConvergenceResult.
        """
        stages_attempted = []
        total_iter = 0
        guess = initial_guess if initial_guess is not None else np.zeros(size)

        if nonlinear_devices:
            for dev in nonlinear_devices:
                self.nr_solver.add_nonlinear_device(dev)

        # Stage 0: Direct NR
        stages_attempted.append("direct")
        result = self.nr_solver.solve(matrix_builder, size, guess)
        total_iter += result.iterations
        if result.converged:
            return ConvergenceResult(True, result.solution, "direct", total_iter, stages_attempted)

        logger.info("Direct NR failed, trying GMIN stepping")

        # Stage 1: GMIN Stepping
        stages_attempted.append("gmin_stepping")
        gmin_result = self._gmin_stepping(matrix_builder, size, guess)
        total_iter += gmin_result.iterations
        if gmin_result.converged:
            return ConvergenceResult(True, gmin_result.solution, "gmin_stepping", total_iter, stages_attempted)

        logger.info("GMIN stepping failed, trying source stepping")

        # Stage 2: Source Stepping
        stages_attempted.append("source_stepping")
        ss_result = self._source_stepping(matrix_builder, size, guess, source_values)
        total_iter += ss_result.iterations
        if ss_result.converged:
            return ConvergenceResult(True, ss_result.solution, "source_stepping", total_iter, stages_attempted)

        logger.info("Source stepping failed, trying pseudo-transient")

        # Stage 3: Pseudo-Transient
        stages_attempted.append("pseudo_transient")
        pt_result = self._pseudo_transient(matrix_builder, size, guess)
        total_iter += pt_result.iterations
        if pt_result.converged:
            return ConvergenceResult(True, pt_result.solution, "pseudo_transient", total_iter, stages_attempted)

        logger.warning("All convergence methods failed")
        return ConvergenceResult(False, pt_result.solution, "failed", total_iter, stages_attempted)

    def _gmin_stepping(
        self,
        matrix_builder: Callable,
        size: int,
        initial_guess: NDArray,
    ) -> NRResult:
        """GMIN stepping: add large gmin, solve, reduce gmin by 10x, repeat.

        Start with gmin = 1e-3, reduce to target gmin (default 1e-12).
        """
        gmin = 1e-3
        target_gmin = self.options.gmin
        solution = initial_guess.copy()
        total_iterations = 0

        while gmin >= target_gmin:
            def builder_with_gmin(v, _gmin=gmin):
                matrix, rhs = matrix_builder(v)
                # Add gmin across all nodes
                for i in range(min(size, matrix.size)):
                    matrix.add(i, i, _gmin)
                return matrix, rhs

            result = self.nr_solver.solve(builder_with_gmin, size, solution, max_iter=50)
            total_iterations += result.iterations

            if not result.converged:
                return NRResult(False, solution, total_iterations, result.residual)

            solution = result.solution
            gmin /= 10.0

        # Final solve without extra gmin
        result = self.nr_solver.solve(matrix_builder, size, solution, max_iter=50)
        total_iterations += result.iterations

        return NRResult(result.converged, result.solution, total_iterations, result.residual)

    def _source_stepping(
        self,
        matrix_builder: Callable,
        size: int,
        initial_guess: NDArray,
        source_values: Optional[dict] = None,
    ) -> NRResult:
        """Source stepping: ramp sources from 0% to 100% in steps."""
        solution = initial_guess.copy()
        total_iterations = 0
        steps = 10

        for step in range(1, steps + 1):
            scale = step / steps

            def scaled_builder(v, _scale=scale):
                matrix, rhs = matrix_builder(v)
                # Scale the RHS (source excitations)
                rhs_scaled = rhs * _scale
                return matrix, rhs_scaled

            result = self.nr_solver.solve(scaled_builder, size, solution, max_iter=50)
            total_iterations += result.iterations

            if not result.converged:
                return NRResult(False, solution, total_iterations, result.residual)

            solution = result.solution

        return NRResult(True, solution, total_iterations, result.residual)

    def _pseudo_transient(
        self,
        matrix_builder: Callable,
        size: int,
        initial_guess: NDArray,
    ) -> NRResult:
        """Pseudo-transient: add virtual 1nF caps to all nodes, run short sim."""
        solution = initial_guess.copy()
        total_iterations = 0
        c_virtual = 1e-9  # 1nF virtual capacitance
        dt = 1e-6  # 1us timestep
        n_steps = 100

        g_cap = c_virtual / dt  # Companion model conductance

        for _ in range(n_steps):
            v_prev = solution.copy()

            def pt_builder(v, _v_prev=v_prev, _g_cap=g_cap):
                matrix, rhs = matrix_builder(v)
                # Add virtual capacitor companion models
                for i in range(min(size, matrix.size)):
                    matrix.add(i, i, _g_cap)
                    rhs[i] += _g_cap * _v_prev[i]
                return matrix, rhs

            result = self.nr_solver.solve(pt_builder, size, solution, max_iter=20)
            total_iterations += result.iterations

            if not result.converged:
                continue  # Keep going even if individual step doesn't converge perfectly

            solution = result.solution

        # Final solve without virtual caps
        result = self.nr_solver.solve(matrix_builder, size, solution, max_iter=100)
        total_iterations += result.iterations

        return NRResult(result.converged, result.solution, total_iterations, result.residual)
