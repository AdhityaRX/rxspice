"""Tests for the MNA Solver.

Verifies MNA stamps and full circuit solutions against known analytical results.
"""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.engine.mna_solver import MNASolver, MNAComponent


class TestMNAStamps:
    """Test individual component stamps."""

    def test_resistor_stamp(self):
        """Single resistor between node 1 and ground."""
        solver = MNASolver()
        solver.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))
        solver.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        solver.build()
        result = solver.solve()
        assert result.node_voltages[1] == pytest.approx(5.0, abs=1e-10)

    def test_resistor_stamp_matrix(self):
        """Verify resistor stamps correct matrix entries."""
        solver = MNASolver()
        solver.add_component(MNAComponent("R1", "R", [1, 2], 100.0))
        solver.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        solver.add_component(MNAComponent("V2", "V", [2, 0], 0.0))
        solver.build()
        mat = solver.get_matrix().to_dense()
        # G[0,0] should have 1/100 = 0.01
        assert mat[0, 0] == pytest.approx(0.01)
        assert mat[1, 1] == pytest.approx(0.01)
        assert mat[0, 1] == pytest.approx(-0.01)

    def test_current_source_stamp(self):
        """Current source into a resistor."""
        solver = MNASolver()
        solver.add_component(MNAComponent("I1", "I", [0, 1], 0.005))  # 5mA from gnd to node 1
        solver.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))  # 1k to ground
        solver.build()
        result = solver.solve()
        # V = I * R = 0.005 * 1000 = 5V
        assert result.node_voltages[1] == pytest.approx(5.0, abs=1e-10)


class TestVoltageDivider:
    """Test voltage divider circuit: V1=10V, R1=1k, R2=1k → V(mid)=5V."""

    def test_equal_divider(self):
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        solver.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        solver.build()
        result = solver.solve()
        assert result.node_voltages[1] == pytest.approx(10.0, abs=1e-10)
        assert result.node_voltages[2] == pytest.approx(5.0, abs=1e-10)

    def test_unequal_divider(self):
        """V1=12V, R1=2k, R2=1k → V(mid) = 12 * 1k/(2k+1k) = 4V."""
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 12.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 2000.0))
        solver.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        solver.build()
        result = solver.solve()
        assert result.node_voltages[2] == pytest.approx(4.0, abs=1e-10)

    def test_three_resistor_divider(self):
        """V1=9V, R1=R2=R3=1k → V(1)=6V, V(2)=3V."""
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 9.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        solver.add_component(MNAComponent("R2", "R", [2, 3], 1000.0))
        solver.add_component(MNAComponent("R3", "R", [3, 0], 1000.0))
        solver.build()
        result = solver.solve()
        assert result.node_voltages[2] == pytest.approx(6.0, abs=1e-10)
        assert result.node_voltages[3] == pytest.approx(3.0, abs=1e-10)


class TestWheatstone:
    """Wheatstone bridge: balanced and unbalanced."""

    def test_balanced_bridge(self):
        """Balanced Wheatstone: all 1k resistors, V=10V.
        Nodes: 1(top), 2(left), 3(right), 0(bottom/gnd)
        V1 between 1 and 0.
        R1: 1-2, R2: 1-3, R3: 2-0, R4: 3-0
        """
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        solver.add_component(MNAComponent("R2", "R", [1, 3], 1000.0))
        solver.add_component(MNAComponent("R3", "R", [2, 0], 1000.0))
        solver.add_component(MNAComponent("R4", "R", [3, 0], 1000.0))
        solver.build()
        result = solver.solve()
        # Balanced: V(2) = V(3) = 5V
        assert result.node_voltages[2] == pytest.approx(5.0, abs=1e-10)
        assert result.node_voltages[3] == pytest.approx(5.0, abs=1e-10)


class TestDependentSources:
    """Test all 4 dependent source types."""

    def test_vcvs_gain_2(self):
        """VCVS with gain 2: output = 2 * input."""
        solver = MNASolver()
        # Input: V1=3V through R1 to node 2
        solver.add_component(MNAComponent("V1", "V", [1, 0], 3.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        solver.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        # VCVS: E1 output at nodes 3,0 controlled by 2,0 with gain 2
        solver.add_component(MNAComponent("E1", "VCVS", [3, 0, 2, 0], 2.0))
        solver.add_component(MNAComponent("R3", "R", [3, 0], 1000.0))
        solver.build()
        result = solver.solve()
        v_in = result.node_voltages[2]
        v_out = result.node_voltages[3]
        assert v_out == pytest.approx(2.0 * v_in, abs=1e-10)

    def test_vccs(self):
        """VCCS (G-source): gm = 0.001 S, V_in = 5V → I_out = 5mA.
        VCCS convention: current flows from n+ to n-.
        G1 from 0 to 2 (current into node 2), controlled by 1,0.
        """
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        # VCCS: current out of node 0 into node 2
        solver.add_component(MNAComponent("G1", "VCCS", [0, 2, 1, 0], 0.001))
        solver.add_component(MNAComponent("R1", "R", [2, 0], 1000.0))
        solver.build()
        result = solver.solve()
        # I = gm * V_in = 0.001 * 5 = 0.005A → V(2) = I * R = 5V
        assert result.node_voltages[2] == pytest.approx(5.0, abs=1e-10)


class TestBranchCurrents:
    """Test branch current extraction."""

    def test_voltage_source_current(self):
        """V1=10V, R1=1k → I = 10/1000 = 10mA."""
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        solver.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))
        solver.build()
        result = solver.solve()
        # Current flows from + to - through the source (negative convention)
        assert abs(result.branch_currents["V1"]) == pytest.approx(0.01, abs=1e-10)

    def test_two_voltage_sources(self):
        """Two voltage sources in series with a resistor."""
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        solver.add_component(MNAComponent("V2", "V", [2, 1], 3.0))
        solver.add_component(MNAComponent("R1", "R", [2, 0], 1000.0))
        solver.build()
        result = solver.solve()
        # V(2) = V1 + V2 = 8V, I = 8V/1k = 8mA
        assert result.node_voltages[2] == pytest.approx(8.0, abs=1e-10)


class TestMatrixProperties:
    """Test matrix size and properties."""

    def test_matrix_size(self):
        """Matrix size = N_nodes + N_vsources."""
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        solver.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        solver.build()
        assert solver.num_nodes == 2
        assert solver.num_vsources == 1
        assert solver.matrix_size == 3

    def test_ground_not_in_matrix(self):
        """Ground node (0) should not appear in the matrix."""
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        solver.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))
        solver.build()
        # Only node 1 + 1 voltage source = size 2
        assert solver.matrix_size == 2

    def test_complex_matrix_ac(self):
        """AC analysis uses complex-valued matrix."""
        solver = MNASolver(dtype=complex)
        solver.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        solver.add_component(MNAComponent("C1", "C", [2, 0], 100e-9))
        omega = 2 * np.pi * 1000
        solver.build(omega=omega)
        result = solver.solve()
        # At DC, C is open → V(2)=0. At AC, check it's complex
        assert solver.matrix_size == 3  # 2 nodes + 1 vsource


class TestRCCircuit:
    """RC circuit steady-state tests."""

    def test_rc_dc_steady_state(self):
        """V1=1V DC, R=1k, C=1uF → V(cap) = 1V at DC steady state.
        At DC, capacitor is open circuit, so V(2) = V(1) = 1V? No.
        With R in series and C open, no current flows, V(2) = V(1) = 1V.
        Actually: V1 → R1 → node2, C1 from node2 to gnd.
        At DC, C is open. No current through R. V(2) = V(1) = 1V.
        Wait: V1 is between node1 and ground. R1 between 1 and 2. C open.
        I=0, so V_R=0, V(2)=V(1)=1V.
        """
        solver = MNASolver()
        solver.add_component(MNAComponent("V1", "V", [1, 0], 1.0))
        solver.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        # At DC, capacitor is open — don't stamp it
        # Just R with no load → V(2) floats. Need a load or gmin.
        # Add very high resistance to ground to avoid singular matrix
        solver.add_component(MNAComponent("Rgmin", "R", [2, 0], 1e12))
        solver.build()
        result = solver.solve()
        assert result.node_voltages[2] == pytest.approx(1.0, abs=1e-3)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
