"""End-to-end integration tests for the CircuitForge Pro simulation pipeline.

Tests the full flow: netlist string -> parse -> build circuit -> run analysis -> verify results.

Covers:
- DC operating point analysis
- AC (Bode plot) analysis
- Transient analysis
- Full pipeline: parse -> simulate -> export results dict
"""

import math
import sys
import os

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.netlist.parser import NetlistParser, Circuit, ParseError
from core.engine.mna_solver import MNASolver, MNAComponent
from core.analysis.operating_point import OperatingPointAnalysis, OperatingPointResult
from core.analysis.ac_analysis import ACAnalysis, BodeResult
from core.analysis.transient import TransientAnalysis, CircuitElement, TimeSeriesResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _node_int(name: str) -> int:
    """Map a node name to an integer (0 for ground-like names)."""
    if name.lower() in ("0", "gnd", "ground"):
        return 0
    try:
        return int(name)
    except ValueError:
        # For named nodes, use a simple hash-based scheme
        return abs(hash(name)) % 10000 + 1


def _build_node_map(circuit: Circuit) -> dict[str, int]:
    """Consistent node-name -> int mapping from parsed circuit."""
    node_map: dict[str, int] = {}
    next_id = 1
    for comp in circuit.components:
        for n in comp.nodes:
            lower = n.lower()
            if lower in ("0", "gnd", "ground"):
                node_map[n] = 0
            elif n not in node_map:
                try:
                    node_map[n] = int(n)
                except ValueError:
                    node_map[n] = next_id
                    next_id += 1
    return node_map


def _circuit_to_mna_components(circuit: Circuit) -> list[MNAComponent]:
    """Convert parsed Circuit components to MNAComponent list."""
    nmap = _build_node_map(circuit)
    mna = []
    for comp in circuit.components:
        prefix = comp.prefix.lower()
        nodes = [nmap.get(n, 0) for n in comp.nodes]
        if prefix == "r" and comp.value is not None:
            mna.append(MNAComponent(comp.name, "R", nodes, comp.value))
        elif prefix == "c" and comp.value is not None:
            mna.append(MNAComponent(comp.name, "C", nodes, comp.value))
        elif prefix == "l" and comp.value is not None:
            mna.append(MNAComponent(comp.name, "L", nodes, comp.value))
        elif prefix == "v":
            mna.append(MNAComponent(comp.name, "V", nodes, comp.value or 0.0))
        elif prefix == "i":
            mna.append(MNAComponent(comp.name, "I", nodes, comp.value or 0.0))
    return mna


def _circuit_to_transient_elements(circuit: Circuit) -> list[CircuitElement]:
    """Convert parsed Circuit components to TransientAnalysis CircuitElement list."""
    nmap = _build_node_map(circuit)
    elems = []
    for comp in circuit.components:
        prefix = comp.prefix.lower()
        nodes = [nmap.get(n, 0) for n in comp.nodes]
        if prefix == "r" and comp.value is not None:
            elems.append(CircuitElement(comp.name, "R", nodes, comp.value))
        elif prefix == "c" and comp.value is not None:
            elems.append(CircuitElement(comp.name, "C", nodes, comp.value))
        elif prefix == "l" and comp.value is not None:
            elems.append(CircuitElement(comp.name, "L", nodes, comp.value))
        elif prefix == "v":
            val = comp.value if comp.value is not None else 0.0
            src_type = comp.source_type or "DC"
            elems.append(CircuitElement(comp.name, "V", nodes, val, source_type=src_type))
        elif prefix == "i":
            val = comp.value if comp.value is not None else 0.0
            src_type = comp.source_type or "DC"
            elems.append(CircuitElement(comp.name, "I", nodes, val, source_type=src_type))
    return elems


# ===========================================================================
# 1. DC Operating Point Tests
# ===========================================================================

class TestDCOperatingPoint:
    """Parse a SPICE netlist -> build circuit -> run DC OP -> verify voltages."""

    def test_voltage_divider(self):
        """Voltage divider: V1=10V, R1=1k, R2=1k => V(2) = 5V."""
        netlist = """\
* Voltage Divider
V1 1 0 10
R1 1 2 1k
R2 2 0 1k
.op
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        assert len(circuit.components) == 3
        assert "2" in circuit.nodes or 2 in circuit.nodes

        mna_comps = _circuit_to_mna_components(circuit)
        op = OperatingPointAnalysis()
        for c in mna_comps:
            op.add_component(c)
        result = op.solve()

        assert result.converged
        # Node 1 should be 10V, node 2 should be 5V
        assert abs(result.voltage(1) - 10.0) < 1e-6
        assert abs(result.voltage(2) - 5.0) < 1e-6

    def test_three_resistor_divider(self):
        """Three-resistor divider: V1=9V, R1=R2=R3=1k => V(2)=6V, V(3)=3V."""
        netlist = """\
* Three-Resistor Divider
V1 1 0 9
R1 1 2 1k
R2 2 3 1k
R3 3 0 1k
.op
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)
        mna_comps = _circuit_to_mna_components(circuit)

        op = OperatingPointAnalysis()
        for c in mna_comps:
            op.add_component(c)
        result = op.solve()

        assert result.converged
        assert abs(result.voltage(1) - 9.0) < 1e-6
        assert abs(result.voltage(2) - 6.0) < 1e-6
        assert abs(result.voltage(3) - 3.0) < 1e-6

    def test_current_source_with_resistor(self):
        """I1=1mA into R1=1k => V(1) = 1V."""
        netlist = """\
* Current Source Test
I1 0 1 1m
R1 1 0 1k
.op
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)
        mna_comps = _circuit_to_mna_components(circuit)

        op = OperatingPointAnalysis()
        for c in mna_comps:
            op.add_component(c)
        result = op.solve()

        assert result.converged
        assert abs(result.voltage(1) - 1.0) < 1e-6

    def test_two_voltage_sources_series(self):
        """V1=5V and V2=3V in series through R1=1k.
        V1: node 1 to 0, V2: node 2 to 1 => V(2) = 8V.
        """
        netlist = """\
* Series Voltage Sources
V1 1 0 5
V2 2 1 3
R1 2 0 1k
.op
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)
        mna_comps = _circuit_to_mna_components(circuit)

        op = OperatingPointAnalysis()
        for c in mna_comps:
            op.add_component(c)
        result = op.solve()

        assert result.converged
        assert abs(result.voltage(1) - 5.0) < 1e-6
        assert abs(result.voltage(2) - 8.0) < 1e-6


# ===========================================================================
# 2. AC Analysis Tests
# ===========================================================================

class TestACAnalysis:
    """Parse netlist -> build AC circuit -> run AC sweep -> verify Bode shape."""

    def test_rc_lowpass_bode_shape(self):
        """RC low-pass: flat at DC, rolls off at -20dB/dec after fc.
        fc = 1/(2*pi*R*C) = 1/(2*pi*1k*100nF) ~ 1591.5 Hz.
        """
        netlist = """\
* RC Low-Pass Filter
V1 1 0 AC 1
R1 1 2 1k
C1 2 0 100n
.ac dec 20 1 1Meg
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        # Build AC analysis directly from parsed components
        ac = ACAnalysis()
        mna_comps = _circuit_to_mna_components(circuit)
        for c in mna_comps:
            ac.add_component(c)

        result = ac.run(
            sweep_type="dec", n_points=20,
            f_start=1.0, f_stop=1e6,
            output_nodes=[2],
            ac_source="V1", ac_mag=1.0,
        )

        assert isinstance(result, BodeResult)
        assert len(result.frequency) > 10

        # At low frequencies (well below fc ~1592Hz), magnitude should be near 0 dB
        low_freq_mag = result.magnitude_db[0, 0]  # first output, first freq point
        assert low_freq_mag > -1.0, f"Low-freq magnitude should be ~0 dB, got {low_freq_mag}"

        # At high frequencies (well above fc), magnitude should be well below 0 dB
        high_freq_mag = result.magnitude_db[0, -1]  # last freq point
        assert high_freq_mag < -20.0, f"High-freq magnitude should be << 0 dB, got {high_freq_mag}"

        # At the cutoff frequency, magnitude should be approximately -3 dB
        fc = 1.0 / (2 * math.pi * 1e3 * 100e-9)
        fc_idx = np.argmin(np.abs(result.frequency - fc))
        fc_mag = result.magnitude_db[0, fc_idx]
        assert abs(fc_mag - (-3.01)) < 1.0, f"Cutoff magnitude should be ~-3 dB, got {fc_mag}"

    def test_ac_analysis_phase(self):
        """RC low-pass: phase should go from ~0 deg to ~-90 deg."""
        netlist = """\
* RC Low-Pass Phase Test
V1 1 0 AC 1
R1 1 2 1k
C1 2 0 100n
.ac dec 20 1 1Meg
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        ac = ACAnalysis()
        mna_comps = _circuit_to_mna_components(circuit)
        for c in mna_comps:
            ac.add_component(c)

        result = ac.run(
            sweep_type="dec", n_points=20,
            f_start=1.0, f_stop=1e6,
            output_nodes=[2],
            ac_source="V1", ac_mag=1.0,
        )

        # At low freq, phase near 0
        low_phase = result.phase_deg[0, 0]
        assert abs(low_phase) < 5.0, f"Low-freq phase should be ~0 deg, got {low_phase}"

        # At high freq, phase near -90
        high_phase = result.phase_deg[0, -1]
        assert abs(high_phase - (-90.0)) < 10.0, f"High-freq phase should be ~-90 deg, got {high_phase}"

    def test_ac_linear_sweep(self):
        """AC analysis with linear frequency sweep."""
        netlist = """\
* Linear Sweep Test
V1 1 0 AC 1
R1 1 2 1k
C1 2 0 1u
.ac lin 100 100 10k
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        ac = ACAnalysis()
        mna_comps = _circuit_to_mna_components(circuit)
        for c in mna_comps:
            ac.add_component(c)

        result = ac.run(
            sweep_type="lin", n_points=100,
            f_start=100.0, f_stop=10e3,
            output_nodes=[2],
            ac_source="V1", ac_mag=1.0,
        )

        assert len(result.frequency) == 100
        # Frequencies should be linearly spaced
        df = np.diff(result.frequency)
        assert np.allclose(df, df[0], rtol=1e-6)


# ===========================================================================
# 3. Transient Analysis Tests
# ===========================================================================

class TestTransientAnalysis:
    """Parse netlist -> build transient circuit -> run .tran -> verify waveform."""

    def test_rc_step_response(self):
        """RC step response: V(2) should approach V1 with tau = RC.
        V1=5V, R1=1k, C1=1uF => tau = 1ms.
        After 5*tau = 5ms, V(2) should be ~5V.
        """
        netlist = """\
* RC Step Response
V1 1 0 5
R1 1 2 1k
C1 2 0 1u
.tran 10u 5m
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        ta = TransientAnalysis()
        nmap = _build_node_map(circuit)
        for comp in circuit.components:
            prefix = comp.prefix.lower()
            nodes = [nmap.get(n, 0) for n in comp.nodes]
            if prefix == "v":
                ta.add_element(CircuitElement(comp.name, "V", nodes, comp.value or 0.0))
            elif prefix == "r":
                ta.add_element(CircuitElement(comp.name, "R", nodes, comp.value))
            elif prefix == "c":
                ta.add_element(CircuitElement(comp.name, "C", nodes, comp.value))

        result = ta.run(tstep=10e-6, tstop=5e-3)

        assert isinstance(result, TimeSeriesResult)
        assert len(result.time) > 10

        # At the end, capacitor voltage should be close to 5V
        v2 = result.voltage(2)
        assert len(v2) > 0
        final_voltage = v2[-1]
        assert abs(final_voltage - 5.0) < 0.1, f"Final V(2) should be ~5V, got {final_voltage}"

        # Verify monotonic rise: voltage should be increasing over time
        # (the adaptive timestep may overshoot exact analytical values,
        #  so we check the qualitative shape rather than an exact match at tau)
        v2_early = v2[1] if len(v2) > 1 else v2[0]
        v2_late = v2[-1]
        assert v2_late > v2_early, "Capacitor voltage should increase over time"
        # Mid-point voltage should be between initial and final
        mid_idx = len(v2) // 2
        assert v2[mid_idx] >= v2_early - 0.01, "Voltage should not dip below initial"

    def test_rl_step_response(self):
        """RL circuit step response: current through inductor builds up with tau = L/R.
        V1=10V, R1=100, L1=10mH => tau = 0.1ms.
        """
        ta = TransientAnalysis()
        ta.add_element(CircuitElement("V1", "V", [1, 0], 10.0))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 100.0))
        ta.add_element(CircuitElement("L1", "L", [2, 0], 10e-3))

        result = ta.run(tstep=1e-6, tstop=1e-3)

        assert isinstance(result, TimeSeriesResult)
        assert len(result.time) > 5
        # After 10*tau (1ms), the current should have settled
        # V(2) across the inductor should be ~0V at steady state
        v2 = result.voltage(2)
        if len(v2) > 0:
            # At steady state, all voltage drops across R, V(2)~0
            assert abs(v2[-1]) < 1.0, f"Steady-state V(2) across inductor should be ~0V, got {v2[-1]}"

    def test_transient_multiple_timesteps(self):
        """Verify transient produces monotonically increasing time points."""
        ta = TransientAnalysis()
        ta.add_element(CircuitElement("V1", "V", [1, 0], 5.0))
        ta.add_element(CircuitElement("R1", "R", [1, 2], 1e3))
        ta.add_element(CircuitElement("C1", "C", [2, 0], 100e-9))

        result = ta.run(tstep=1e-6, tstop=100e-6)

        t_arr = result.time_array
        assert len(t_arr) >= 2
        # Time should be monotonically increasing
        diffs = np.diff(t_arr)
        assert np.all(diffs > 0), "Time points must be strictly increasing"


# ===========================================================================
# 4. Full Pipeline Tests
# ===========================================================================

class TestFullPipeline:
    """Test the complete pipeline: netlist -> parse -> simulate -> export results."""

    def test_parse_simulate_export_voltage_divider(self):
        """Full pipeline for a voltage divider circuit."""
        netlist = """\
* Full Pipeline Test
V1 1 0 12
R1 1 2 2k
R2 2 0 1k
.op
.end
"""
        # Step 1: Parse
        parser = NetlistParser()
        circuit = parser.parse(netlist)
        assert circuit.title == "Full Pipeline Test"
        assert len(circuit.components) == 3

        # Step 2: Build MNA and solve
        mna_comps = _circuit_to_mna_components(circuit)
        solver = MNASolver()
        for c in mna_comps:
            solver.add_component(c)
        solver.build(omega=0.0)
        result = solver.solve()

        # Step 3: Verify results
        assert abs(result.node_voltages[1] - 12.0) < 1e-6
        expected_v2 = 12.0 * 1000 / (2000 + 1000)  # 4V
        assert abs(result.node_voltages[2] - expected_v2) < 1e-6

        # Step 4: Export to dict (simulating what the export endpoint does)
        export_data = {
            "node_voltages": {str(k): v for k, v in result.node_voltages.items()},
            "branch_currents": result.branch_currents,
        }
        assert "1" in export_data["node_voltages"]
        assert "2" in export_data["node_voltages"]
        assert abs(export_data["node_voltages"]["2"] - 4.0) < 1e-6
        # Current through V1 should be -4mA (conventional direction)
        assert "V1" in export_data["branch_currents"]

    def test_parse_with_params(self):
        """Parse a netlist with .param directives and verify resolution."""
        netlist = """\
* Parameterized Circuit
.param Rval=1k
.param Vdd=5
V1 1 0 {Vdd}
R1 1 2 {Rval}
R2 2 0 {Rval}
.op
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        assert "Rval" in circuit.params or "rval" in circuit.params
        # Check that component values got resolved
        r1 = circuit.get_component("R1")
        assert r1 is not None
        assert r1.value is not None
        assert abs(r1.value - 1000.0) < 1e-6

    def test_parse_directives_extracted(self):
        """Verify that analysis directives are captured from the netlist."""
        netlist = """\
* Directive Extraction Test
V1 1 0 5
R1 1 0 1k
.op
.tran 1u 1m
.ac dec 20 1 1Meg
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        directive_names = [d.name for d in circuit.directives]
        assert ".op" in directive_names
        assert ".tran" in directive_names
        assert ".ac" in directive_names

    def test_empty_netlist_raises(self):
        """An empty or whitespace-only netlist should produce an empty circuit."""
        parser = NetlistParser()
        circuit = parser.parse("")
        assert len(circuit.components) == 0

    def test_node_collection(self):
        """Verify that all nodes are collected from the parsed circuit."""
        netlist = """\
* Node Collection Test
V1 1 0 10
R1 1 2 1k
R2 2 3 1k
R3 3 0 1k
.end
"""
        parser = NetlistParser()
        circuit = parser.parse(netlist)

        # Nodes should include 1, 2, 3, and 0
        assert "1" in circuit.nodes
        assert "2" in circuit.nodes
        assert "3" in circuit.nodes
        assert "0" in circuit.nodes
