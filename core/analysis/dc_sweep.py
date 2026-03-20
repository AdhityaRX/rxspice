"""DC Sweep Analysis (.dc).

Sweeps one or more independent sources over a range of values and computes
the DC operating point at each step. Supports:
- Single source linear sweep
- Nested sweeps up to 3 levels deep
- Returns parameter values and node voltages at each sweep point

Reference: SRD REQ-SIM-003, SPICE .dc analysis
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Any
from dataclasses import dataclass, field

from core.engine.mna_solver import MNASolver, MNAComponent, MNAResult
from core.analysis.operating_point import OperatingPointAnalysis, OperatingPointResult
from core.options import SimulatorOptions


@dataclass
class SweepParameter:
    """Definition of a single sweep parameter.

    Attributes:
        source_name: Name of the source to sweep (e.g., "V1").
        start: Starting value.
        stop: Ending value (inclusive).
        step: Step size (must be positive; direction inferred from start/stop).
    """
    source_name: str
    start: float
    stop: float
    step: float

    @property
    def num_points(self) -> int:
        """Number of sweep points."""
        if self.step == 0:
            return 1
        n = int(round(abs(self.stop - self.start) / abs(self.step))) + 1
        return max(n, 1)

    @property
    def values(self) -> NDArray:
        """Array of sweep values from start to stop."""
        if self.step == 0:
            return np.array([self.start])
        n = self.num_points
        return np.linspace(self.start, self.stop, n)


@dataclass
class DCSweepResult:
    """Result of a DC sweep analysis.

    Attributes:
        sweep_params: List of SweepParameter definitions (one per nesting level).
        param_values: List of arrays, one per sweep parameter, containing the
            values at each sweep point. For nested sweeps, the outer sweep
            index varies slowest.
        node_voltages: Dict mapping node number to array of voltages at each
            sweep point. Shape matches the total number of points.
        branch_currents: Dict mapping source name to array of currents.
        converged: Array of booleans indicating convergence at each point.
    """
    sweep_params: list[SweepParameter]
    param_values: list[NDArray]
    node_voltages: dict[int, NDArray]
    branch_currents: dict[str, NDArray]
    converged: NDArray

    @property
    def num_points(self) -> int:
        """Total number of sweep points."""
        return len(self.converged)

    def voltage(self, node: int) -> NDArray:
        """Get voltage array for a node across all sweep points."""
        return self.node_voltages.get(node, np.zeros(self.num_points))

    def current(self, source_name: str) -> NDArray:
        """Get current array for a branch across all sweep points."""
        return self.branch_currents.get(source_name, np.zeros(self.num_points))


class DCSweepAnalysis:
    """DC Sweep analysis engine.

    Sweeps one or more sources and computes DC operating point at each step.

    Usage:
        sweep = DCSweepAnalysis()
        sweep.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        sweep.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        sweep.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        result = sweep.run(
            SweepParameter("V1", 0.0, 10.0, 1.0)
        )
    """

    def __init__(self, options: Optional[SimulatorOptions] = None):
        self.options = options or SimulatorOptions()
        self._components: list[MNAComponent] = []

    def add_component(self, comp: MNAComponent) -> None:
        """Add a circuit component."""
        self._components.append(comp)

    def run(self, *sweep_params: SweepParameter) -> DCSweepResult:
        """Run DC sweep with one or more nested sweep parameters.

        Args:
            *sweep_params: One to three SweepParameter objects. The first
                is the innermost (fastest-varying) sweep. Additional params
                define outer (slower-varying) nested sweeps.

        Returns:
            DCSweepResult with all parameter values and node voltages.

        Raises:
            ValueError: If no sweep parameters provided or more than 3.
        """
        if len(sweep_params) == 0:
            raise ValueError("At least one sweep parameter is required")
        if len(sweep_params) > 3:
            raise ValueError("Maximum 3 nested sweep levels supported")

        params = list(sweep_params)

        # Generate all sweep value combinations
        # params[0] is innermost (fastest), params[-1] is outermost (slowest)
        value_arrays = [p.values for p in params]

        # Build meshgrid for nested sweeps
        # For a single sweep, this is just the values array
        if len(params) == 1:
            all_combos = [value_arrays[0]]
            total_points = len(value_arrays[0])
        else:
            # Create meshgrid: outer sweeps vary slowest
            # Reverse order for meshgrid so that index 0 varies fastest
            grids = np.meshgrid(*value_arrays, indexing='ij')
            all_combos = [g.ravel() for g in grids]
            total_points = len(all_combos[0])

        # Collect all unique node numbers from components
        all_nodes: set[int] = set()
        all_vsource_names: set[str] = set()
        for comp in self._components:
            for node in comp.nodes:
                if node != 0:
                    all_nodes.add(node)
            if comp.comp_type in ("V", "VCVS", "CCVS", "CCCS", "L"):
                all_vsource_names.add(comp.name)

        # Initialize result storage
        node_voltages: dict[int, list[float]] = {n: [] for n in sorted(all_nodes)}
        node_voltages[0] = []  # Ground
        branch_currents: dict[str, list[float]] = {n: [] for n in sorted(all_vsource_names)}
        converged_list: list[bool] = []
        param_value_lists: list[list[float]] = [[] for _ in params]

        # Run sweep
        for point_idx in range(total_points):
            # Record parameter values at this point
            for p_idx in range(len(params)):
                param_value_lists[p_idx].append(float(all_combos[p_idx][point_idx]))

            # Build operating point analysis with updated source values
            op = OperatingPointAnalysis(self.options)

            for comp in self._components:
                # Check if this component is being swept
                sweep_value = None
                for p_idx, param in enumerate(params):
                    if comp.name == param.source_name:
                        sweep_value = float(all_combos[p_idx][point_idx])
                        break

                if sweep_value is not None:
                    # Create modified component with swept value
                    swept_comp = MNAComponent(
                        name=comp.name,
                        comp_type=comp.comp_type,
                        nodes=comp.nodes,
                        value=sweep_value,
                        params=comp.params,
                    )
                    op.add_component(swept_comp)
                else:
                    op.add_component(comp)

            # Solve operating point
            op_result = op.solve()
            converged_list.append(op_result.converged)

            # Store results
            for node in node_voltages:
                node_voltages[node].append(op_result.voltage(node))
            for name in branch_currents:
                branch_currents[name].append(op_result.current(name))

        # Convert to numpy arrays
        result_node_voltages = {n: np.array(v) for n, v in node_voltages.items()}
        result_branch_currents = {n: np.array(v) for n, v in branch_currents.items()}
        result_param_values = [np.array(pv) for pv in param_value_lists]

        return DCSweepResult(
            sweep_params=params,
            param_values=result_param_values,
            node_voltages=result_node_voltages,
            branch_currents=result_branch_currents,
            converged=np.array(converged_list),
        )

    def reset(self) -> None:
        """Clear all components."""
        self._components.clear()
