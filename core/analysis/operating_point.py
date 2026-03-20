"""DC Operating Point Analysis (.op).

Computes the DC steady-state of a circuit:
- Capacitors treated as open circuits (removed)
- Inductors treated as short circuits (zero-voltage sources)
- All sources set to their DC values
- Nonlinear devices solved via Newton-Raphson iteration

Returns all node voltages and branch currents.

Reference: SRD REQ-SIM-001, SPICE .op analysis
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Any
from dataclasses import dataclass, field

from core.engine.mna_solver import MNASolver, MNAComponent, MNAResult
from core.engine.newton_raphson import NRSolver, NonlinearDevice
from core.math_engine.sparse_matrix import SparseMatrix
from core.options import SimulatorOptions


@dataclass
class OperatingPointResult:
    """Result of DC operating point analysis."""
    node_voltages: dict[int, float]
    branch_currents: dict[str, float]
    converged: bool = True
    iterations: int = 1
    method: str = "direct"  # "direct" for linear, "newton-raphson" for nonlinear

    def voltage(self, node: int) -> float:
        """Get voltage at a node."""
        return self.node_voltages.get(node, 0.0)

    def current(self, source_name: str) -> float:
        """Get branch current through a voltage source or inductor."""
        return self.branch_currents.get(source_name, 0.0)

    def __repr__(self) -> str:
        lines = ["Operating Point:"]
        for node, v in sorted(self.node_voltages.items()):
            lines.append(f"  V({node}) = {v:.6g} V")
        for name, i in sorted(self.branch_currents.items()):
            lines.append(f"  I({name}) = {i:.6g} A")
        return "\n".join(lines)


class OperatingPointAnalysis:
    """DC Operating Point solver.

    Builds an MNA system from circuit components, treating:
    - Capacitors as open circuits (no stamp)
    - Inductors as short circuits (V=0 voltage sources)
    - Sources at their DC values

    For purely linear circuits, solves directly via LU factorization.
    For circuits with nonlinear devices (diodes, BJTs, MOSFETs),
    uses Newton-Raphson iteration via NRSolver.
    """

    def __init__(self, options: Optional[SimulatorOptions] = None):
        self.options = options or SimulatorOptions()
        self._components: list[MNAComponent] = []
        self._nonlinear_devices: list[NonlinearDevice] = []

    def add_component(self, comp: MNAComponent) -> None:
        """Add a circuit component for analysis.

        Components with comp_type:
        - 'R': Resistor
        - 'V': Independent voltage source
        - 'I': Independent current source
        - 'C': Capacitor (ignored at DC -- open circuit)
        - 'L': Inductor (treated as V=0 source -- short circuit)
        - 'VCVS', 'VCCS', 'CCVS', 'CCCS': Dependent sources
        """
        self._components.append(comp)

    def add_nonlinear_device(self, device: NonlinearDevice) -> None:
        """Register a nonlinear device for NR iteration."""
        self._nonlinear_devices.append(device)

    def _prepare_dc_components(self) -> list[MNAComponent]:
        """Prepare component list for DC analysis.

        - Capacitors are removed (open circuit at DC)
        - Inductors become V=0 voltage sources (short circuit at DC)
        """
        dc_components = []
        for comp in self._components:
            if comp.comp_type == "C":
                # Capacitor is open circuit at DC -- skip
                continue
            elif comp.comp_type == "L":
                # Inductor is short circuit at DC -- model as V=0 source
                dc_comp = MNAComponent(
                    name=comp.name,
                    comp_type="V",
                    nodes=comp.nodes,
                    value=0.0,
                    params=comp.params,
                )
                dc_components.append(dc_comp)
            else:
                dc_components.append(comp)
        return dc_components

    def _build_linear_solver(self, dc_components: list[MNAComponent]) -> MNASolver:
        """Build and prepare a linear MNA solver."""
        solver = MNASolver()
        for comp in dc_components:
            solver.add_component(comp)
        solver.build(omega=0.0)
        return solver

    def solve(self) -> OperatingPointResult:
        """Compute the DC operating point.

        Returns:
            OperatingPointResult with all node voltages and branch currents.
        """
        dc_components = self._prepare_dc_components()

        if not self._nonlinear_devices:
            return self._solve_linear(dc_components)
        else:
            return self._solve_nonlinear(dc_components)

    def _solve_linear(self, dc_components: list[MNAComponent]) -> OperatingPointResult:
        """Solve a purely linear DC circuit directly."""
        solver = self._build_linear_solver(dc_components)
        mna_result = solver.solve()

        return OperatingPointResult(
            node_voltages=mna_result.node_voltages,
            branch_currents=mna_result.branch_currents,
            converged=True,
            iterations=1,
            method="direct",
        )

    def _solve_nonlinear(self, dc_components: list[MNAComponent]) -> OperatingPointResult:
        """Solve a circuit with nonlinear devices using Newton-Raphson."""
        # Build a template solver to determine matrix size and mappings
        template_solver = MNASolver()
        for comp in dc_components:
            template_solver.add_component(comp)
        template_solver.build(omega=0.0)
        size = template_solver.matrix_size

        nr_solver = NRSolver(self.options)
        for device in self._nonlinear_devices:
            nr_solver.add_nonlinear_device(device)

        def matrix_builder(v: NDArray):
            solver = MNASolver()
            for comp in dc_components:
                solver.add_component(comp)
            solver.build(omega=0.0)
            return solver.get_matrix(), solver.get_rhs()

        nr_result = nr_solver.solve(
            matrix_builder=matrix_builder,
            size=size,
            initial_guess=None,
            is_transient=False,
        )

        # Extract node voltages and branch currents from the NR solution
        # Rebuild the node map to interpret the solution vector
        ref_solver = self._build_linear_solver(dc_components)
        n_nodes = ref_solver.num_nodes
        inv_node_map = {v: k for k, v in ref_solver._node_map.items()}

        node_voltages = {0: 0.0}
        for idx in range(n_nodes):
            node = inv_node_map[idx]
            node_voltages[node] = float(nr_result.solution[idx])

        branch_currents = {}
        for name, idx in ref_solver._vs_map.items():
            branch_currents[name] = float(nr_result.solution[idx])

        return OperatingPointResult(
            node_voltages=node_voltages,
            branch_currents=branch_currents,
            converged=nr_result.converged,
            iterations=nr_result.iterations,
            method="newton-raphson",
        )

    def reset(self) -> None:
        """Clear all components and devices."""
        self._components.clear()
        self._nonlinear_devices.clear()
