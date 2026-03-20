"""Tests for DC Analysis Suite: Operating Point, DC Sweep, and Transfer Function.

Covers:
1. Voltage divider .op: V1=10V, R1=1k, R2=1k -> V(mid)=5V
2. Current source .op: I1=1mA, R1=1k -> V=1V
3. DC sweep: V1 from 0 to 10V -> linear V(out) for divider
4. Nested DC sweep
5. Transfer function: divider gain = R2/(R1+R2)
6. Additional edge cases and validations
"""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.engine.mna_solver import MNAComponent
from core.analysis.operating_point import OperatingPointAnalysis, OperatingPointResult
from core.analysis.dc_sweep import DCSweepAnalysis, SweepParameter, DCSweepResult
from core.analysis.transfer_function import TransferFunctionAnalysis, TransferFunctionResult


class TestOperatingPoint:
    """Test DC operating point analysis."""

    def test_voltage_divider_op(self):
        """Voltage divider: V1=10V, R1=1k, R2=1k -> V(mid)=5V."""
        op = OperatingPointAnalysis()
        op.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        op.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        op.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        result = op.solve()

        assert result.converged is True
        assert result.voltage(1) == pytest.approx(10.0, abs=1e-10)
        assert result.voltage(2) == pytest.approx(5.0, abs=1e-10)
        assert result.voltage(0) == pytest.approx(0.0, abs=1e-10)
        assert result.method == "direct"

    def test_current_source_op(self):
        """Current source: I1=1mA into R1=1k -> V=1V."""
        op = OperatingPointAnalysis()
        # Current from ground (node 0) to node 1
        op.add_component(MNAComponent("I1", "I", [0, 1], 0.001))
        op.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))
        result = op.solve()

        assert result.converged is True
        assert result.voltage(1) == pytest.approx(1.0, abs=1e-10)

    def test_capacitor_open_at_dc(self):
        """Capacitor is open circuit at DC: V1=5V, R=1k, C=1uF.
        With C open, no current flows through R, so V(2) = V(1) = 5V.
        Add a large Rgmin to avoid singular matrix for floating node.
        """
        op = OperatingPointAnalysis()
        op.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        op.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        op.add_component(MNAComponent("C1", "C", [2, 0], 1e-6))
        # Add gmin resistor to prevent floating node
        op.add_component(MNAComponent("Rgmin", "R", [2, 0], 1e12))
        result = op.solve()

        assert result.converged is True
        assert result.voltage(2) == pytest.approx(5.0, abs=1e-3)

    def test_inductor_short_at_dc(self):
        """Inductor is short circuit at DC: V1=10V, R=1k, L=1mH.
        L shorts node 2 to node 3, so V(2)=V(3).
        Circuit: V1(1,0) - R1(1,2) - L1(2,3) - R2(3,0)
        At DC: L is short, so total R = R1 + R2 = 2k.
        I = 10/2000 = 5mA, V(2) = 10 - 5mA*1k = 5V, V(3) = 5V.
        """
        op = OperatingPointAnalysis()
        op.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        op.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        op.add_component(MNAComponent("L1", "L", [2, 3], 1e-3))
        op.add_component(MNAComponent("R2", "R", [3, 0], 1000.0))
        result = op.solve()

        assert result.converged is True
        assert result.voltage(2) == pytest.approx(5.0, abs=1e-6)
        assert result.voltage(3) == pytest.approx(5.0, abs=1e-6)

    def test_branch_currents(self):
        """Verify branch current through voltage source."""
        op = OperatingPointAnalysis()
        op.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        op.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))
        result = op.solve()

        # Current through V1: I = V/R = 10/1000 = 10mA
        assert abs(result.current("V1")) == pytest.approx(0.01, abs=1e-10)


class TestDCSweep:
    """Test DC sweep analysis."""

    def test_single_sweep_voltage_divider(self):
        """Sweep V1 from 0 to 10V: V(out) should be linear = V1 * R2/(R1+R2)."""
        sweep = DCSweepAnalysis()
        sweep.add_component(MNAComponent("V1", "V", [1, 0], 0.0))
        sweep.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        sweep.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        param = SweepParameter("V1", 0.0, 10.0, 1.0)
        result = sweep.run(param)

        assert result.num_points == 11
        assert np.all(result.converged)

        # V(2) = V1 * 0.5 for each sweep point
        expected = param.values * 0.5
        np.testing.assert_allclose(result.voltage(2), expected, atol=1e-10)

    def test_sweep_linearity(self):
        """Verify the sweep produces linearly spaced output for a linear circuit."""
        sweep = DCSweepAnalysis()
        sweep.add_component(MNAComponent("V1", "V", [1, 0], 0.0))
        sweep.add_component(MNAComponent("R1", "R", [1, 2], 2000.0))
        sweep.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        param = SweepParameter("V1", 0.0, 12.0, 2.0)
        result = sweep.run(param)

        # V(2) = V1 * 1k/(2k+1k) = V1/3
        expected = param.values / 3.0
        np.testing.assert_allclose(result.voltage(2), expected, atol=1e-10)

        # Check parameter values were recorded correctly
        np.testing.assert_allclose(result.param_values[0], param.values, atol=1e-10)

    def test_nested_dc_sweep(self):
        """Nested sweep: sweep V1 and R1 effectively via two voltage sources.

        Circuit: V1(1,0), V2(3,0), R1(1,2)=1k, R2(2,0)=1k, R3(3,4)=1k, R4(4,0)=1k
        Sweep V1 from 0 to 4V step 2V, V2 from 0 to 6V step 3V.

        This creates a 3x3 grid = 9 total points.
        """
        sweep = DCSweepAnalysis()
        sweep.add_component(MNAComponent("V1", "V", [1, 0], 0.0))
        sweep.add_component(MNAComponent("V2", "V", [3, 0], 0.0))
        sweep.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        sweep.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))
        sweep.add_component(MNAComponent("R3", "R", [3, 4], 1000.0))
        sweep.add_component(MNAComponent("R4", "R", [4, 0], 1000.0))

        param1 = SweepParameter("V1", 0.0, 4.0, 2.0)  # 3 points: 0, 2, 4
        param2 = SweepParameter("V2", 0.0, 6.0, 3.0)  # 3 points: 0, 3, 6

        result = sweep.run(param1, param2)

        # 3 * 3 = 9 total points
        assert result.num_points == 9
        assert np.all(result.converged)

        # V(2) depends only on V1: V(2) = V1 * 0.5
        # V(4) depends only on V2: V(4) = V2 * 0.5
        for i in range(result.num_points):
            v1_val = result.param_values[0][i]
            v2_val = result.param_values[1][i]
            assert result.node_voltages[2][i] == pytest.approx(v1_val * 0.5, abs=1e-10)
            assert result.node_voltages[4][i] == pytest.approx(v2_val * 0.5, abs=1e-10)

    def test_sweep_parameter_values(self):
        """Verify SweepParameter generates correct values."""
        param = SweepParameter("V1", 0.0, 10.0, 2.5)
        assert param.num_points == 5
        np.testing.assert_allclose(param.values, [0.0, 2.5, 5.0, 7.5, 10.0], atol=1e-10)

    def test_sweep_no_params_raises(self):
        """Running sweep with no parameters raises ValueError."""
        sweep = DCSweepAnalysis()
        sweep.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        sweep.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))
        with pytest.raises(ValueError, match="At least one sweep parameter"):
            sweep.run()


class TestTransferFunction:
    """Test transfer function analysis."""

    def test_voltage_divider_gain(self):
        """Voltage divider: gain = R2 / (R1 + R2) = 1k / 2k = 0.5."""
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        tf.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        tf.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        result = tf.run(input_source="V1", output_node=2, output_ref_node=0)

        assert result.gain == pytest.approx(0.5, abs=1e-10)

    def test_voltage_divider_rin(self):
        """Voltage divider Rin = R1 + R2 = 2k (seen from the source)."""
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        tf.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        tf.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        result = tf.run(input_source="V1", output_node=2, output_ref_node=0)

        # Rin: unit voltage at input (node 1 to 0), measure current.
        # With V_test=1V at nodes 1,0: I = 1V / (R1+R2) = 1/2000
        # Rin = 1 / I = 2000
        assert result.input_resistance == pytest.approx(2000.0, abs=1e-6)

    def test_voltage_divider_rout(self):
        """Voltage divider Rout = R1 || R2 = 500 Ohms.

        With all independent sources zeroed and unit test at output:
        V1 shorted -> R1 is now from node 1 to ground via the short.
        Test voltage at node 2: sees R1 (to ground via V1 short) in parallel with R2.
        Rout = R1 || R2 = 1k * 1k / (1k + 1k) = 500 Ohms.
        """
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        tf.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        tf.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        result = tf.run(input_source="V1", output_node=2, output_ref_node=0)

        assert result.output_resistance == pytest.approx(500.0, abs=1e-6)

    def test_unequal_divider_gain(self):
        """Unequal divider: R1=2k, R2=1k -> gain = 1/3."""
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 12.0))
        tf.add_component(MNAComponent("R1", "R", [1, 2], 2000.0))
        tf.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        result = tf.run(input_source="V1", output_node=2, output_ref_node=0)

        assert result.gain == pytest.approx(1.0 / 3.0, abs=1e-10)
        assert result.input_resistance == pytest.approx(3000.0, abs=1e-6)
        # Rout = R1 || R2 = 2k*1k/(2k+1k) = 2000/3 ~ 666.67
        assert result.output_resistance == pytest.approx(2000.0 / 3.0, abs=1e-6)

    def test_tf_invalid_source_raises(self):
        """Requesting transfer function with nonexistent source raises error."""
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 5.0))
        tf.add_component(MNAComponent("R1", "R", [1, 0], 1000.0))

        with pytest.raises(ValueError, match="not found"):
            tf.run(input_source="V_nonexistent", output_node=1)

    def test_tf_operating_point_stored(self):
        """Transfer function result includes the operating point."""
        tf = TransferFunctionAnalysis()
        tf.add_component(MNAComponent("V1", "V", [1, 0], 10.0))
        tf.add_component(MNAComponent("R1", "R", [1, 2], 1000.0))
        tf.add_component(MNAComponent("R2", "R", [2, 0], 1000.0))

        result = tf.run(input_source="V1", output_node=2)

        assert result.operating_point is not None
        assert result.operating_point.voltage(2) == pytest.approx(5.0, abs=1e-10)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
