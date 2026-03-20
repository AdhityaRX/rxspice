"""AC (Small-Signal) Frequency-Domain Analysis Engine.

Performs linearized AC analysis of a circuit:
1. Find DC operating point
2. Linearize nonlinear devices around that operating point
3. Sweep frequency, building and solving the complex MNA system at each point
4. Return Bode-plot data (magnitude in dB, phase in degrees)

Supports logarithmic (dec), octave (oct), and linear (lin) frequency sweeps
with up to 10 million frequency points.

Reference: SRD REQ-ANA-002 (AC analysis / frequency response)
"""

from __future__ import annotations

import math
import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass, field
from typing import Optional, Sequence, Union

from core.math_engine.sparse_matrix import SparseMatrix
from core.math_engine.complex_math import magnitude_db, phase_deg
from core.engine.mna_solver import MNASolver, MNAComponent


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------

@dataclass
class BodeResult:
    """Frequency-domain analysis result.

    Attributes:
        frequency: 1-D array of frequency values (Hz).
        magnitude_db: 2-D array of magnitude in dB, shape (n_outputs, n_freq).
        phase_deg: 2-D array of phase in degrees, shape (n_outputs, n_freq).
        complex_voltage: 2-D array of raw complex phasors, shape (n_outputs, n_freq).
        output_nodes: list of output node numbers corresponding to rows.
    """
    frequency: NDArray
    magnitude_db: NDArray
    phase_deg: NDArray
    complex_voltage: NDArray
    output_nodes: list[int] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Frequency sweep generation
# ---------------------------------------------------------------------------

def _generate_frequencies(sweep_type: str, n_points: int,
                          f_start: float, f_stop: float) -> NDArray:
    """Generate frequency array for the requested sweep type.

    Args:
        sweep_type: 'dec' (points per decade), 'oct' (points per octave),
                    or 'lin' (total linear points).
        n_points: Interpretation depends on *sweep_type*:
            - dec: number of points **per decade**
            - oct: number of points **per octave**
            - lin: **total** number of points
        f_start: Start frequency in Hz (must be > 0 for dec/oct).
        f_stop: Stop frequency in Hz.

    Returns:
        1-D numpy array of frequencies in Hz.
    """
    if f_start <= 0 and sweep_type in ("dec", "oct"):
        raise ValueError("f_start must be > 0 for logarithmic sweeps")
    if f_stop <= f_start:
        raise ValueError("f_stop must be > f_start")

    sweep = sweep_type.lower()

    if sweep == "lin":
        return np.linspace(f_start, f_stop, max(n_points, 2))

    elif sweep == "dec":
        num_decades = math.log10(f_stop / f_start)
        total = max(int(round(n_points * num_decades)), 2)
        # Cap at 10 million
        total = min(total, 10_000_000)
        return np.geomspace(f_start, f_stop, total)

    elif sweep == "oct":
        num_octaves = math.log2(f_stop / f_start)
        total = max(int(round(n_points * num_octaves)), 2)
        total = min(total, 10_000_000)
        return np.geomspace(f_start, f_stop, total)

    else:
        raise ValueError(f"Unknown sweep type '{sweep_type}'. Use 'dec', 'oct', or 'lin'.")


# ---------------------------------------------------------------------------
# AC Analysis class
# ---------------------------------------------------------------------------

class ACAnalysis:
    """Small-signal AC frequency-domain analysis.

    Usage::

        ac = ACAnalysis()
        ac.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
        ac.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        ac.add_component(MNAComponent("C1", "C", [2, 0], 100e-9))
        result = ac.run(
            sweep_type="dec", n_points=20,
            f_start=1.0, f_stop=1e6,
            output_nodes=[2],
            ac_source="V1", ac_mag=1.0, ac_phase=0.0,
        )
    """

    def __init__(self):
        self._components: list[MNAComponent] = []

    # ----- circuit building -------------------------------------------------

    def add_component(self, comp: MNAComponent) -> None:
        """Add a component to the circuit under analysis."""
        self._components.append(comp)

    def clear(self) -> None:
        """Remove all components."""
        self._components.clear()

    # ----- main entry point -------------------------------------------------

    def run(
        self,
        sweep_type: str = "dec",
        n_points: int = 20,
        f_start: float = 1.0,
        f_stop: float = 1e6,
        output_nodes: Optional[list[int]] = None,
        ac_source: Optional[str] = None,
        ac_mag: float = 1.0,
        ac_phase: float = 0.0,
    ) -> BodeResult:
        """Execute the AC analysis.

        Args:
            sweep_type: 'dec', 'oct', or 'lin'.
            n_points: Points per decade/octave, or total for lin.
            f_start: Start frequency (Hz).
            f_stop: Stop frequency (Hz).
            output_nodes: Which node voltages to record (default: all non-ground).
            ac_source: Name of the AC excitation source.  If *None*, the first
                       voltage source is used.
            ac_mag: Magnitude of the AC source (V or A).
            ac_phase: Phase of the AC source in degrees.

        Returns:
            BodeResult with frequency, magnitude_db, phase_deg arrays.
        """
        # --- Step 0: identify nodes and voltage-source branch indices -------
        # We need a preliminary build to discover the node map / vs map.
        probe_solver = self._make_solver(dtype=complex, omega=0.0)
        node_map = dict(probe_solver._node_map)   # circuit_node -> matrix idx
        vs_map = dict(probe_solver._vs_map)        # source name -> branch idx
        n_nodes = probe_solver.num_nodes
        size = probe_solver.matrix_size

        if output_nodes is None:
            inv = {v: k for k, v in node_map.items()}
            output_nodes = [inv[i] for i in range(n_nodes)]

        # --- Step 1: Find DC operating point (omega=0) ----------------------
        # For a linear circuit the DC op is just the DC MNA solution.
        dc_solver = self._make_solver(dtype=float, omega=0.0)
        dc_result = dc_solver.solve()
        # (The DC operating point would be used to linearize nonlinear devices;
        #  for the linear components we support here it is not strictly needed,
        #  but the infrastructure is in place.)

        # --- Step 2: Prepare AC excitation ----------------------------------
        if ac_source is None:
            # Pick first voltage source
            for comp in self._components:
                if comp.comp_type == "V":
                    ac_source = comp.name
                    break
        if ac_source is None:
            raise ValueError("No AC source specified and no voltage source found in the circuit.")

        ac_excitation = ac_mag * np.exp(1j * np.radians(ac_phase))

        # --- Step 3: frequency sweep ----------------------------------------
        freqs = _generate_frequencies(sweep_type, n_points, f_start, f_stop)
        n_freq = len(freqs)
        n_out = len(output_nodes)

        # Pre-map output node indices
        out_indices = []
        for n in output_nodes:
            idx = node_map.get(n)
            if idx is None:
                raise ValueError(f"Output node {n} not found in circuit (ground cannot be an output node).")
            out_indices.append(idx)

        # Allocate result arrays
        complex_v = np.empty((n_out, n_freq), dtype=complex)

        # --- Step 4: solve at each frequency --------------------------------
        for fi, f in enumerate(freqs):
            omega = 2.0 * math.pi * f

            # Build a fresh complex MNA solver for this omega
            solver = self._make_solver(dtype=complex, omega=omega)

            # Overwrite the AC source RHS with the excitation phasor
            src_branch = vs_map.get(ac_source)
            if src_branch is not None:
                solver._rhs[src_branch] = ac_excitation

            # Solve Y(s) * V = I
            sol = solver._matrix.solve(solver._rhs)

            # Store output phasors
            for oi, idx in enumerate(out_indices):
                complex_v[oi, fi] = sol[idx]

        # --- Step 5: compute dB / phase ------------------------------------
        mag = magnitude_db(complex_v)
        pha = phase_deg(complex_v)

        return BodeResult(
            frequency=freqs,
            magnitude_db=mag,
            phase_deg=pha,
            complex_voltage=complex_v,
            output_nodes=list(output_nodes),
        )

    # ----- internal helpers -------------------------------------------------

    def _make_solver(self, dtype: type, omega: float) -> MNASolver:
        """Create, populate, and build an MNASolver instance.

        This is intentionally a fresh solver each time so that the matrix is
        built from scratch (important because the reactive stamps change with
        omega).
        """
        solver = MNASolver(dtype=dtype)
        for comp in self._components:
            solver.add_component(comp)
        solver.build(omega=omega)
        return solver
