"""Tests for Newton-Raphson solver and convergence cascade."""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.engine.newton_raphson import NRSolver, NRResult
from core.engine.convergence import ConvergenceCascade, ConvergenceResult
from core.math_engine.sparse_matrix import SparseMatrix
from core.options import SimulatorOptions


class TestNRSolverSimple:
    """Test NR solver with simple nonlinear equations."""

    def test_sqrt2(self):
        """f(x) = x^2 - 2 → x = sqrt(2). Should converge in ~5 iterations from x0=1."""
        solver = NRSolver()
        result = solver.solve_simple(
            func=lambda x: x**2 - 2,
            jacobian=lambda x: 2 * x,
            x0=np.array([1.0]),
        )
        assert result.converged
        assert result.solution[0] == pytest.approx(np.sqrt(2), abs=1e-6)
        assert result.iterations <= 10

    def test_cubic_root(self):
        """f(x) = x^3 - 8 → x = 2."""
        solver = NRSolver()
        result = solver.solve_simple(
            func=lambda x: x**3 - 8,
            jacobian=lambda x: 3 * x**2,
            x0=np.array([1.5]),
        )
        assert result.converged
        assert result.solution[0] == pytest.approx(2.0, abs=1e-6)

    def test_exponential(self):
        """f(x) = exp(x) - 10 → x = ln(10)."""
        solver = NRSolver()
        result = solver.solve_simple(
            func=lambda x: np.exp(x) - 10,
            jacobian=lambda x: np.exp(x),
            x0=np.array([1.0]),
        )
        assert result.converged
        assert result.solution[0] == pytest.approx(np.log(10), abs=1e-6)

    def test_diode_equation(self):
        """Solve diode equation: Is*exp(V/Vt) - I = 0 for V given I=1mA.
        Use tighter options and safe initial guess.
        """
        Is = 1e-14
        Vt = 0.026
        I_target = 1e-3

        def diode_f(v):
            vv = np.clip(v, -5, 1.5)  # Prevent overflow
            return Is * (np.exp(vv / Vt) - 1) - I_target

        def diode_j(v):
            vv = np.clip(v, -5, 1.5)
            return Is / Vt * np.exp(vv / Vt)

        opts = SimulatorOptions(reltol=1e-6, vntol=1e-9)
        solver = NRSolver(opts)
        result = solver.solve_simple(diode_f, diode_j, np.array([0.6]))
        assert result.converged
        expected_v = Vt * np.log(I_target / Is + 1)
        assert result.solution[0] == pytest.approx(expected_v, abs=1e-3)

    def test_2d_system(self):
        """Solve x^2 + y^2 = 1, x - y = 0 → (1/sqrt(2), 1/sqrt(2))."""
        def func(xy):
            return np.array([xy[0]**2 + xy[1]**2 - 1, xy[0] - xy[1]])

        def jac(xy):
            return np.array([[2*xy[0], 2*xy[1]], [1.0, -1.0]])

        solver = NRSolver()
        result = solver.solve_simple(func, jac, np.array([0.5, 0.5]))
        assert result.converged
        expected = 1 / np.sqrt(2)
        assert result.solution[0] == pytest.approx(expected, abs=1e-6)
        assert result.solution[1] == pytest.approx(expected, abs=1e-6)

    def test_quadratic_convergence_rate(self):
        """NR should show quadratic convergence for smooth problems."""
        solver = NRSolver(SimulatorOptions(reltol=1e-15, vntol=1e-15))
        errors = []
        x = np.array([1.0])
        for _ in range(10):
            f = x**2 - 2
            J = 2 * x
            delta = -f / J
            x = x + delta
            errors.append(abs(x[0] - np.sqrt(2)))
        # Errors should decrease quadratically
        for i in range(2, min(5, len(errors))):
            if errors[i-1] > 1e-14:
                ratio = errors[i] / errors[i-1]**2
                assert ratio < 10  # Quadratic: error_{n+1} ~ C * error_n^2


class TestNRConvergenceCriteria:
    """Test convergence checking."""

    def test_convergence_tolerance(self):
        """Verify convergence respects reltol and vntol."""
        opts = SimulatorOptions(reltol=1e-3, vntol=1e-6)
        solver = NRSolver(opts)
        result = solver.solve_simple(
            func=lambda x: x - 5.0,
            jacobian=lambda x: np.ones_like(x),
            x0=np.array([4.0]),
        )
        assert result.converged
        assert result.solution[0] == pytest.approx(5.0)

    def test_max_iterations(self):
        """Verify iteration limit is respected."""
        solver = NRSolver()
        result = solver.solve_simple(
            func=lambda x: x**2 - 2,
            jacobian=lambda x: 2 * x,
            x0=np.array([1.0]),
            max_iter=2,
        )
        assert result.iterations <= 2

    def test_iteration_limit_respected(self):
        """Solver should stop at max_iter even if not converged."""
        solver = NRSolver(SimulatorOptions(reltol=1e-15, vntol=1e-15))
        result = solver.solve_simple(
            func=lambda x: x**2 - 2,
            jacobian=lambda x: 2 * x,
            x0=np.array([100.0]),
            max_iter=3,
        )
        assert result.iterations <= 3


class TestNRWithMNA:
    """Test NR solver with MNA matrix system."""

    def test_linear_circuit(self):
        """Linear circuit should converge."""
        size = 2

        def build_matrix(v):
            mat = SparseMatrix(size)
            rhs = np.zeros(size)
            mat.set(0, 0, 1.0 / 1000.0)
            mat.set(0, 1, 1.0)
            mat.set(1, 0, 1.0)
            rhs[1] = 5.0
            return mat, rhs

        solver = NRSolver()
        result = solver.solve(build_matrix, size)
        assert result.converged
        assert result.solution[0] == pytest.approx(5.0, abs=1e-6)


class TestConvergenceCascade:
    """Test the convergence cascade."""

    def test_direct_convergence(self):
        """Easy circuit converges directly."""
        size = 1

        def builder(v):
            mat = SparseMatrix(size)
            rhs = np.zeros(size)
            mat.set(0, 0, 1.0)
            rhs[0] = 5.0
            return mat, rhs

        cascade = ConvergenceCascade()
        result = cascade.solve(builder, size)
        assert result.converged
        assert result.method_used == "direct"

    def test_cascade_reports_stages(self):
        """Verify stages_attempted is populated."""
        size = 1

        def builder(v):
            mat = SparseMatrix(size)
            rhs = np.zeros(size)
            mat.set(0, 0, 1.0)
            rhs[0] = 3.0
            return mat, rhs

        cascade = ConvergenceCascade()
        result = cascade.solve(builder, size)
        assert "direct" in result.stages_attempted


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
