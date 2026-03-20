"""Small-Signal DC Transfer Function Analysis (.tf).

Computes the small-signal DC transfer function:
- V(out)/V(in): DC voltage gain
- Rin: Input resistance
- Rout: Output resistance

Procedure:
1. Find the DC operating point of the circuit
2. Linearize all nonlinear devices at the operating point
3. Zero all independent sources (V->short, I->open)
4. Apply a unit test source at the input and measure:
   a. Output voltage -> gain = V(out)/V(in) for unit input
   b. Input current -> Rin = V(in)/I(in) = 1/I(in) for unit voltage input
5. Apply a unit test source at the output and measure:
   a. Output current -> Rout = V(out)/I(out) = 1/I(out) for unit voltage output

Reference: SRD REQ-SIM-005, SPICE .tf analysis
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional
from dataclasses import dataclass

from core.engine.mna_solver import MNASolver, MNAComponent, MNAResult
from core.analysis.operating_point import OperatingPointAnalysis, OperatingPointResult
from core.options import SimulatorOptions


@dataclass
class TransferFunctionResult:
    """Result of small-signal DC transfer function analysis.

    Attributes:
        gain: Small-signal DC voltage gain V(output)/V(input).
        input_resistance: Input resistance Rin in Ohms.
        output_resistance: Output resistance Rout in Ohms.
        operating_point: The DC operating point used for linearization.
    """
    gain: float
    input_resistance: float
    output_resistance: float
    operating_point: OperatingPointResult

    def __repr__(self) -> str:
        lines = [
            "Transfer Function Results:",
            f"  Gain (V(out)/V(in)) = {self.gain:.6g}",
            f"  Input Resistance    = {self.input_resistance:.6g} Ohms",
            f"  Output Resistance   = {self.output_resistance:.6g} Ohms",
        ]
        return "\n".join(lines)


class TransferFunctionAnalysis:
    """Small-signal DC transfer function analyzer.

    Computes gain, Rin, and Rout for a circuit by:
    1. Computing the DC operating point
    2. Linearizing the circuit (zeroing independent sources, keeping
       small-signal models of nonlinear devices)
    3. Applying unit test sources and measuring responses

    For a linear circuit, the linearization step simply zeros independent
    sources and uses the same resistive network.

    Usage:
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        tf.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        tf.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        result = tf.run(
            input_source="V1",
            output_node=2,
            output_ref_node=0,
        )
        # gain = R2 / (R1 + R2) = 0.5
    """

    def __init__(self, options: Optional[SimulatorOptions] = None):
        self.options = options or SimulatorOptions()
        self._components: list[MNAComponent] = []

    def add_component(self, comp: MNAComponent) -> None:
        """Add a circuit component."""
        self._components.append(comp)

    def run(
        self,
        input_source: str,
        output_node: int,
        output_ref_node: int = 0,
        input_node: Optional[int] = None,
        input_ref_node: Optional[int] = None,
    ) -> TransferFunctionResult:
        """Run the transfer function analysis.

        Args:
            input_source: Name of the input voltage source (e.g., "V1").
            output_node: Output node number.
            output_ref_node: Output reference node (default: 0 = ground).
            input_node: Input positive node. If None, inferred from the
                input source's node connections.
            input_ref_node: Input reference node. If None, inferred from
                the input source's node connections.

        Returns:
            TransferFunctionResult with gain, Rin, and Rout.
        """
        # Step 1: Find operating point
        op_analysis = OperatingPointAnalysis(self.options)
        for comp in self._components:
            op_analysis.add_component(comp)
        op_result = op_analysis.solve()

        # Find the input source component to get its nodes
        input_comp = None
        for comp in self._components:
            if comp.name == input_source:
                input_comp = comp
                break
        if input_comp is None:
            raise ValueError(f"Input source '{input_source}' not found in components")

        if input_node is None:
            input_node = input_comp.nodes[0]
        if input_ref_node is None:
            input_ref_node = input_comp.nodes[1]

        # Step 2: Build linearized small-signal circuit
        # - Zero all independent voltage sources (replace with V=0, i.e., short)
        # - Zero all independent current sources (remove, i.e., open)
        # - Keep resistors and dependent sources as-is
        # - For the input: replace the specified source with a unit test source

        # Step 3a: Compute gain -- apply unit voltage at input, measure output
        gain = self._compute_gain(
            input_source, input_node, input_ref_node,
            output_node, output_ref_node,
        )

        # Step 3b: Compute Rin -- apply unit voltage at input, measure input current
        rin = self._compute_rin(
            input_source, input_node, input_ref_node,
        )

        # Step 3c: Compute Rout -- apply unit voltage at output, measure output current
        rout = self._compute_rout(
            input_source, output_node, output_ref_node,
        )

        return TransferFunctionResult(
            gain=gain,
            input_resistance=rin,
            output_resistance=rout,
            operating_point=op_result,
        )

    def _build_small_signal_components(
        self,
        test_source_name: str,
        test_source_nodes: tuple[int, int],
        test_value: float,
        exclude_source: Optional[str] = None,
    ) -> list[MNAComponent]:
        """Build the small-signal component list.

        Independent sources are zeroed:
        - Voltage sources become V=0 (short circuit)
        - Current sources are removed (open circuit)
        The test source replaces the specified source.
        """
        ss_components = []

        for comp in self._components:
            if comp.name == exclude_source:
                # This source is being replaced by the test source
                continue

            if comp.comp_type == "V":
                # Zero independent voltage source (short circuit: V=0)
                ss_components.append(MNAComponent(
                    name=comp.name,
                    comp_type="V",
                    nodes=comp.nodes,
                    value=0.0,
                    params=comp.params,
                ))
            elif comp.comp_type == "I":
                # Zero independent current source (open circuit: remove)
                continue
            elif comp.comp_type == "C":
                # Capacitor is open at DC small-signal
                continue
            elif comp.comp_type == "L":
                # Inductor is short at DC small-signal (V=0)
                ss_components.append(MNAComponent(
                    name=comp.name,
                    comp_type="V",
                    nodes=comp.nodes,
                    value=0.0,
                    params=comp.params,
                ))
            else:
                # Resistors, dependent sources remain as-is
                ss_components.append(comp)

        # Add the test source
        ss_components.append(MNAComponent(
            name=test_source_name,
            comp_type="V",
            nodes=list(test_source_nodes),
            value=test_value,
        ))

        return ss_components

    def _solve_small_signal(self, components: list[MNAComponent]) -> MNAResult:
        """Build and solve a small-signal MNA system."""
        solver = MNASolver()
        for comp in components:
            solver.add_component(comp)
        solver.build(omega=0.0)
        return solver.solve()

    def _compute_gain(
        self,
        input_source: str,
        input_node: int,
        input_ref_node: int,
        output_node: int,
        output_ref_node: int,
    ) -> float:
        """Compute small-signal DC gain V(out)/V(in).

        Apply unit voltage at input, measure output voltage.
        """
        test_name = input_source
        components = self._build_small_signal_components(
            test_source_name=test_name,
            test_source_nodes=(input_node, input_ref_node),
            test_value=1.0,
            exclude_source=input_source,
        )
        result = self._solve_small_signal(components)

        v_out = result.node_voltages.get(output_node, 0.0)
        v_ref = result.node_voltages.get(output_ref_node, 0.0)
        return v_out - v_ref

    def _compute_rin(
        self,
        input_source: str,
        input_node: int,
        input_ref_node: int,
    ) -> float:
        """Compute input resistance Rin = V(in) / I(in).

        Apply unit voltage at input, measure the current through the test source.
        Rin = 1.0 / |I_test| since V_test = 1V.
        """
        test_name = input_source
        components = self._build_small_signal_components(
            test_source_name=test_name,
            test_source_nodes=(input_node, input_ref_node),
            test_value=1.0,
            exclude_source=input_source,
        )
        result = self._solve_small_signal(components)

        i_test = result.branch_currents.get(test_name, 0.0)
        if abs(i_test) < 1e-30:
            return float("inf")  # No current = infinite input resistance
        return 1.0 / abs(i_test)

    def _compute_rout(
        self,
        input_source: str,
        output_node: int,
        output_ref_node: int,
    ) -> float:
        """Compute output resistance Rout = V(out) / I(out).

        Zero the input source, apply unit voltage at output, measure current.
        Rout = 1.0 / |I_test| since V_test = 1V.
        """
        # For Rout: zero ALL independent sources including the input,
        # then apply unit test voltage at the output
        test_name = "__tf_rout_test__"

        ss_components = []
        for comp in self._components:
            if comp.comp_type == "V":
                # Zero all voltage sources (including input)
                ss_components.append(MNAComponent(
                    name=comp.name,
                    comp_type="V",
                    nodes=comp.nodes,
                    value=0.0,
                    params=comp.params,
                ))
            elif comp.comp_type == "I":
                # Remove all current sources
                continue
            elif comp.comp_type == "C":
                continue
            elif comp.comp_type == "L":
                ss_components.append(MNAComponent(
                    name=comp.name,
                    comp_type="V",
                    nodes=comp.nodes,
                    value=0.0,
                    params=comp.params,
                ))
            else:
                ss_components.append(comp)

        # Add unit test source at output
        ss_components.append(MNAComponent(
            name=test_name,
            comp_type="V",
            nodes=[output_node, output_ref_node],
            value=1.0,
        ))

        result = self._solve_small_signal(ss_components)

        i_test = result.branch_currents.get(test_name, 0.0)
        if abs(i_test) < 1e-30:
            return float("inf")
        return 1.0 / abs(i_test)

    def reset(self) -> None:
        """Clear all components."""
        self._components.clear()
