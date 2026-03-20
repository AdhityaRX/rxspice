#!/usr/bin/env python3
"""Performance benchmarks for CircuitForge Pro simulation engine.

Benchmarks:
1. MNA matrix solve for various matrix sizes (10x10, 50x50, 100x100)
2. RC transient simulation with various tstop values
3. AC analysis sweep with various n_points settings

Run:
    python -m benchmarks.bench_simulation
    # or
    python benchmarks/bench_simulation.py
"""

import sys
import os
import time
from typing import Callable

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.engine.mna_solver import MNASolver, MNAComponent
from core.analysis.ac_analysis import ACAnalysis
from core.analysis.transient import TransientAnalysis, CircuitElement
from core.math_engine.sparse_matrix import SparseMatrix


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _bench(func: Callable, n_runs: int = 3, warmup: int = 1) -> tuple[float, float]:
    """Run a benchmark function multiple times, return (mean_seconds, std_seconds).

    Performs warmup runs first (not counted).
    """
    for _ in range(warmup):
        func()

    times = []
    for _ in range(n_runs):
        t0 = time.perf_counter()
        func()
        t1 = time.perf_counter()
        times.append(t1 - t0)

    return float(np.mean(times)), float(np.std(times))


def _print_table(title: str, rows: list[tuple], headers: tuple):
    """Print a formatted results table."""
    print()
    print(f"{'=' * 72}")
    print(f"  {title}")
    print(f"{'=' * 72}")

    # Compute column widths
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val)))

    # Add padding
    col_widths = [w + 2 for w in col_widths]

    # Header
    header_line = "".join(str(h).ljust(col_widths[i]) for i, h in enumerate(headers))
    print(f"  {header_line}")
    print(f"  {'-' * sum(col_widths)}")

    # Rows
    for row in rows:
        line = "".join(str(v).ljust(col_widths[i]) for i, v in enumerate(row))
        print(f"  {line}")

    print()


# ===========================================================================
# 1. MNA Matrix Solve Benchmark
# ===========================================================================

def bench_mna_solve():
    """Benchmark MNA solve for resistor ladder circuits of various sizes."""
    sizes = [10, 50, 100]
    rows = []

    for n in sizes:
        def run_mna(size=n):
            # Build a resistor ladder: V1 -> R1 -> R2 -> ... -> Rn -> GND
            # This produces an (n+1) node circuit with n resistors + 1 voltage source
            solver = MNASolver()
            solver.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
            for i in range(size):
                solver.add_component(
                    MNAComponent(f"R{i+1}", "R", [i + 1, i + 2 if i < size - 1 else 0], 1000.0)
                )
            solver.build(omega=0.0)
            solver.solve()

        mean_t, std_t = _bench(run_mna, n_runs=5)
        matrix_dim = f"{n}x{n}"
        throughput = 1.0 / mean_t if mean_t > 0 else float('inf')
        rows.append((
            matrix_dim,
            f"{mean_t * 1e3:.3f} ms",
            f"{std_t * 1e3:.3f} ms",
            f"{throughput:.0f} solves/s",
        ))

    _print_table(
        "MNA Matrix Solve (resistor ladder)",
        rows,
        ("Matrix Size", "Mean Time", "Std Dev", "Throughput"),
    )


# ===========================================================================
# 2. Transient Simulation Benchmark
# ===========================================================================

def bench_transient():
    """Benchmark RC transient simulation for various tstop values."""
    tstops = [100e-6, 1e-3, 5e-3]
    tstep = 1e-6
    rows = []

    for tstop in tstops:
        def run_tran(ts=tstop):
            ta = TransientAnalysis()
            ta.add_element(CircuitElement("V1", "V", [1, 0], 5.0))
            ta.add_element(CircuitElement("R1", "R", [1, 2], 1e3))
            ta.add_element(CircuitElement("C1", "C", [2, 0], 100e-9))
            result = ta.run(tstep=tstep, tstop=ts)
            return result

        mean_t, std_t = _bench(run_tran, n_runs=3)
        # Run once more to get step count
        result = run_tran()
        n_steps = len(result.time)
        steps_per_sec = n_steps / mean_t if mean_t > 0 else float('inf')
        rows.append((
            f"{tstop * 1e3:.1f} ms",
            f"{n_steps}",
            f"{mean_t * 1e3:.3f} ms",
            f"{std_t * 1e3:.3f} ms",
            f"{steps_per_sec:.0f} steps/s",
        ))

    _print_table(
        "RC Transient Simulation (V1=5V, R=1k, C=100nF, tstep=1us)",
        rows,
        ("tstop", "Steps", "Mean Time", "Std Dev", "Throughput"),
    )


# ===========================================================================
# 3. AC Analysis Sweep Benchmark
# ===========================================================================

def bench_ac_sweep():
    """Benchmark AC analysis for various numbers of frequency points."""
    n_points_list = [10, 50, 100, 200]
    rows = []

    for n_pts in n_points_list:
        def run_ac(np_=n_pts):
            ac = ACAnalysis()
            ac.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
            ac.add_component(MNAComponent("R1", "R", [1, 2], 1e3))
            ac.add_component(MNAComponent("C1", "C", [2, 0], 100e-9))
            result = ac.run(
                sweep_type="dec", n_points=np_,
                f_start=1.0, f_stop=1e6,
                output_nodes=[2],
                ac_source="V1", ac_mag=1.0,
            )
            return result

        mean_t, std_t = _bench(run_ac, n_runs=3)
        # Run once to get actual freq count
        result = run_ac()
        n_freqs = len(result.frequency)
        freqs_per_sec = n_freqs / mean_t if mean_t > 0 else float('inf')
        rows.append((
            f"{n_pts} pts/dec",
            f"{n_freqs} freqs",
            f"{mean_t * 1e3:.3f} ms",
            f"{std_t * 1e3:.3f} ms",
            f"{freqs_per_sec:.0f} freqs/s",
        ))

    _print_table(
        "AC Analysis Sweep (RC LPF, f=1Hz..1MHz, dec sweep)",
        rows,
        ("Points/Dec", "Total Freqs", "Mean Time", "Std Dev", "Throughput"),
    )


# ===========================================================================
# 4. Raw SparseMatrix Solve Benchmark
# ===========================================================================

def bench_sparse_solve():
    """Benchmark raw SparseMatrix creation + solve for various sizes."""
    sizes = [10, 50, 100]
    rows = []

    for n in sizes:
        def run_sparse(size=n):
            # Create a diagonally dominant matrix (guaranteed solvable)
            mat = SparseMatrix(size)
            rhs = np.ones(size)
            for i in range(size):
                mat.add(i, i, float(size + 1))  # diagonal dominance
                if i > 0:
                    mat.add(i, i - 1, -1.0)
                if i < size - 1:
                    mat.add(i, i + 1, -1.0)
            mat.solve(rhs)

        mean_t, std_t = _bench(run_sparse, n_runs=5)
        throughput = 1.0 / mean_t if mean_t > 0 else float('inf')
        rows.append((
            f"{n}x{n}",
            f"{mean_t * 1e3:.3f} ms",
            f"{std_t * 1e3:.3f} ms",
            f"{throughput:.0f} solves/s",
        ))

    _print_table(
        "Raw SparseMatrix Solve (tridiagonal system)",
        rows,
        ("Matrix Size", "Mean Time", "Std Dev", "Throughput"),
    )


# ===========================================================================
# Main
# ===========================================================================

def main():
    print()
    print("CircuitForge Pro - Performance Benchmarks")
    print("=" * 72)

    bench_sparse_solve()
    bench_mna_solve()
    bench_transient()
    bench_ac_sweep()

    print("All benchmarks complete.")
    print()


if __name__ == "__main__":
    main()
