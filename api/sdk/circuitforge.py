"""CircuitForge Pro Python SDK.

High-level API for circuit simulation:

    import circuitforge as cf
    design = cf.open('circuit.cir')
    sim = design.run_transient(stop='10m')
    v_out = sim.get_trace('V(out)')
    print(v_out.mean(), v_out.rms(), v_out.pk_pk())
    sim.plot()
"""

from __future__ import annotations

import math
import os
from typing import Any, Optional

import numpy as np
from numpy.typing import NDArray


class Trace:
    """A simulation waveform trace (voltage or current vs time).

    Attributes:
        name: Signal name, e.g. 'V(out)' or 'I(R1)'.
        time: 1-D numpy array of time values.
        data: 1-D numpy array of signal values.
    """

    def __init__(self, name: str, time: NDArray, data: NDArray):
        self.name = name
        self.time = np.asarray(time, dtype=float)
        self.data = np.asarray(data, dtype=float)

    def mean(self) -> float:
        """Compute the arithmetic mean of the trace data."""
        if len(self.data) == 0:
            return 0.0
        return float(np.mean(self.data))

    def rms(self) -> float:
        """Compute the root-mean-square of the trace data."""
        if len(self.data) == 0:
            return 0.0
        return float(np.sqrt(np.mean(self.data ** 2)))

    def pk_pk(self) -> float:
        """Compute the peak-to-peak amplitude."""
        if len(self.data) == 0:
            return 0.0
        return float(np.max(self.data) - np.min(self.data))

    def max(self) -> float:
        """Maximum value in the trace."""
        if len(self.data) == 0:
            return 0.0
        return float(np.max(self.data))

    def min(self) -> float:
        """Minimum value in the trace."""
        if len(self.data) == 0:
            return 0.0
        return float(np.min(self.data))

    def plot(self, ax=None, **kwargs):
        """Plot this trace using matplotlib.

        Args:
            ax: Optional matplotlib axes to plot on.
            **kwargs: Passed to ax.plot().

        Returns:
            The matplotlib axes object.
        """
        import matplotlib.pyplot as plt
        if ax is None:
            fig, ax = plt.subplots()
        ax.plot(self.time, self.data, label=self.name, **kwargs)
        ax.set_xlabel("Time (s)")
        ax.set_ylabel(self.name)
        ax.legend()
        ax.grid(True)
        return ax

    def __len__(self) -> int:
        return len(self.data)

    def __repr__(self) -> str:
        return f"Trace('{self.name}', {len(self.data)} points)"


class Simulation:
    """Holds the results of a simulation run.

    Contains all trace data and provides access by signal name.
    """

    def __init__(self, analysis: str, traces: dict[str, Trace],
                 time_array: Optional[NDArray] = None):
        self.analysis = analysis
        self._traces = traces
        self.time = time_array

    def get_trace(self, name: str) -> Trace:
        """Retrieve a trace by name (e.g. 'V(out)', 'I(V1)').

        Args:
            name: Signal name. Case-insensitive.

        Returns:
            The Trace object.

        Raises:
            KeyError: If trace not found.
        """
        # Try exact match first, then case-insensitive
        if name in self._traces:
            return self._traces[name]
        lower = name.lower()
        for key, trace in self._traces.items():
            if key.lower() == lower:
                return trace
        raise KeyError(f"Trace '{name}' not found. Available: {list(self._traces.keys())}")

    @property
    def trace_names(self) -> list[str]:
        """List of all available trace names."""
        return list(self._traces.keys())

    def plot(self, traces: Optional[list[str]] = None, **kwargs):
        """Plot simulation results using matplotlib.

        Args:
            traces: List of trace names to plot. If None, plots all.
            **kwargs: Passed to each trace's plot() call.

        Returns:
            The matplotlib figure.
        """
        import matplotlib.pyplot as plt

        if traces is None:
            traces = self.trace_names

        fig, axes = plt.subplots(len(traces), 1, figsize=(10, 3 * len(traces)),
                                  squeeze=False, sharex=True)
        for i, name in enumerate(traces):
            trace = self.get_trace(name)
            trace.plot(ax=axes[i, 0], **kwargs)

        axes[-1, 0].set_xlabel("Time (s)")
        fig.suptitle(f"{self.analysis} Analysis Results")
        fig.tight_layout()
        return fig

    def __repr__(self) -> str:
        return f"Simulation('{self.analysis}', {len(self._traces)} traces)"


def _parse_eng_value(s: str) -> float:
    """Parse engineering notation value like '10m', '4.7k', '100u'."""
    suffixes = {
        'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6,
        'm': 1e-3, 'k': 1e3, 'meg': 1e6, 'g': 1e9, 't': 1e12,
    }
    s = s.strip().lower()
    # Try plain float first
    try:
        return float(s)
    except ValueError:
        pass
    # Try with suffix
    for suffix, multiplier in sorted(suffixes.items(), key=lambda x: -len(x[0])):
        if s.endswith(suffix):
            num_part = s[:-len(suffix)]
            try:
                return float(num_part) * multiplier
            except ValueError:
                continue
    raise ValueError(f"Cannot parse value: '{s}'")


class Circuit:
    """Represents a parsed circuit, ready for simulation.

    Created via ``circuitforge.open()`` or by providing netlist text directly.
    """

    def __init__(self, netlist: str, filepath: Optional[str] = None):
        self.netlist = netlist
        self.filepath = filepath
        self._parsed = None

    def _ensure_parsed(self):
        """Lazy-parse the netlist using the core parser."""
        if self._parsed is not None:
            return
        import sys
        # Allow importing core modules
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        from core.netlist.parser import NetlistParser
        parser = NetlistParser()
        self._parsed = parser.parse(self.netlist)

    @property
    def title(self) -> str:
        self._ensure_parsed()
        return self._parsed.title

    @property
    def components(self):
        self._ensure_parsed()
        return self._parsed.components

    @property
    def nodes(self) -> set:
        self._ensure_parsed()
        return self._parsed.nodes

    def run_op(self) -> Simulation:
        """Run DC operating point analysis.

        Returns:
            Simulation object with node voltage traces (single-point).
        """
        self._ensure_parsed()

        from core.engine.mna_solver import MNASolver, MNAComponent
        from api.routes.simulate import _build_mna_components

        mna_components = _build_mna_components(self._parsed)
        solver = MNASolver()
        for comp in mna_components:
            solver.add_component(comp)
        solver.build(omega=0.0)
        result = solver.solve()

        traces = {}
        time_arr = np.array([0.0])
        for node_id, voltage in result.node_voltages.items():
            name = f"V({node_id})"
            traces[name] = Trace(name, time_arr, np.array([voltage]))

        for source, current in result.branch_currents.items():
            name = f"I({source})"
            traces[name] = Trace(name, time_arr, np.array([current]))

        return Simulation("op", traces, time_arr)

    def run_transient(self, stop: str = "1m", step: Optional[str] = None,
                      start: str = "0") -> Simulation:
        """Run transient analysis using simple Euler integration.

        Args:
            stop: Stop time (e.g. '10m' for 10ms).
            step: Time step (e.g. '10u'). Default is stop/1000.
            start: Start time. Default '0'.

        Returns:
            Simulation with time-domain traces.
        """
        self._ensure_parsed()

        t_stop = _parse_eng_value(stop)
        t_start = _parse_eng_value(start)
        if step is not None:
            dt = _parse_eng_value(step)
        else:
            dt = (t_stop - t_start) / 1000.0

        from core.engine.mna_solver import MNASolver, MNAComponent
        from api.routes.simulate import _build_mna_components

        mna_components = _build_mna_components(self._parsed)

        # Identify voltage sources for time-varying updates
        vs_components = [c for c in mna_components if c.comp_type == "V"]
        parsed_sources = {}
        for comp in self._parsed.components:
            if comp.prefix.lower() == "v":
                parsed_sources[comp.name] = comp

        # Time stepping
        n_steps = int((t_stop - t_start) / dt) + 1
        time_points = np.linspace(t_start, t_stop, n_steps)

        # Storage: node_id -> list of voltages, source_name -> list of currents
        voltage_traces: dict[int, list[float]] = {}
        current_traces: dict[str, list[float]] = {}

        for t in time_points:
            solver = MNASolver()

            for comp in mna_components:
                if comp.comp_type == "V":
                    # Update voltage source value for time-varying sources
                    src_parsed = parsed_sources.get(comp.name)
                    if src_parsed and src_parsed.source_type == "SINE" and src_parsed.source_params:
                        params = src_parsed.source_params
                        # SINE: Voff Vamp Freq [Td Theta Phi]
                        voff = float(params[0]) if len(params) > 0 else 0.0
                        vamp = float(params[1]) if len(params) > 1 else comp.value
                        freq = float(params[2]) if len(params) > 2 else 1000.0
                        v_t = voff + vamp * math.sin(2 * math.pi * freq * t)
                        updated = MNAComponent(
                            name=comp.name, comp_type="V",
                            nodes=comp.nodes, value=v_t,
                        )
                        solver.add_component(updated)
                    elif src_parsed and src_parsed.source_type == "PULSE" and src_parsed.source_params:
                        params = src_parsed.source_params
                        v1 = float(params[0]) if len(params) > 0 else 0.0
                        v2 = float(params[1]) if len(params) > 1 else comp.value
                        td = float(params[2]) if len(params) > 2 else 0.0
                        tr = float(params[3]) if len(params) > 3 else 1e-9
                        tf = float(params[4]) if len(params) > 4 else 1e-9
                        ton = float(params[5]) if len(params) > 5 else 0.5e-3
                        tper = float(params[6]) if len(params) > 6 else 1e-3
                        if t < td:
                            v_t = v1
                        else:
                            t_rel = (t - td) % tper
                            if t_rel < tr:
                                v_t = v1 + (v2 - v1) * t_rel / tr
                            elif t_rel < tr + ton:
                                v_t = v2
                            elif t_rel < tr + ton + tf:
                                v_t = v2 + (v1 - v2) * (t_rel - tr - ton) / tf
                            else:
                                v_t = v1
                        updated = MNAComponent(
                            name=comp.name, comp_type="V",
                            nodes=comp.nodes, value=v_t,
                        )
                        solver.add_component(updated)
                    else:
                        solver.add_component(comp)
                else:
                    solver.add_component(comp)

            solver.build(omega=0.0)
            result = solver.solve()

            for node_id, voltage in result.node_voltages.items():
                if node_id not in voltage_traces:
                    voltage_traces[node_id] = []
                voltage_traces[node_id].append(voltage)

            for source, current in result.branch_currents.items():
                if source not in current_traces:
                    current_traces[source] = []
                current_traces[source].append(current)

        # Build Trace objects
        traces = {}
        for node_id, values in voltage_traces.items():
            name = f"V({node_id})"
            traces[name] = Trace(name, time_points, np.array(values))

        for source, values in current_traces.items():
            name = f"I({source})"
            traces[name] = Trace(name, time_points, np.array(values))

        return Simulation("transient", traces, time_points)

    def run_ac(self, sweep: str = "dec", points: int = 20,
               fstart: float = 1.0, fstop: float = 1e6,
               output_nodes: Optional[list[int]] = None) -> Simulation:
        """Run AC small-signal analysis.

        Args:
            sweep: Sweep type ('dec', 'oct', 'lin').
            points: Points per decade/octave or total.
            fstart: Start frequency (Hz).
            fstop: Stop frequency (Hz).
            output_nodes: Nodes to record. Default: all.

        Returns:
            Simulation with frequency-domain traces.
        """
        self._ensure_parsed()

        from core.engine.mna_solver import MNAComponent
        from core.analysis.ac_analysis import ACAnalysis
        from api.routes.simulate import _build_mna_components

        mna_components = _build_mna_components(self._parsed)

        ac = ACAnalysis()
        for comp in mna_components:
            ac.add_component(comp)

        bode = ac.run(
            sweep_type=sweep, n_points=points,
            f_start=fstart, f_stop=fstop,
            output_nodes=output_nodes,
        )

        traces = {}
        freq = bode.frequency
        for i, node in enumerate(bode.output_nodes):
            mag_name = f"V({node})_dB"
            traces[mag_name] = Trace(mag_name, freq, bode.magnitude_db[i])
            phase_name = f"V({node})_phase"
            traces[phase_name] = Trace(phase_name, freq, bode.phase_deg[i])

        return Simulation("ac", traces, freq)

    def __repr__(self) -> str:
        title = self.title if self._parsed else "(unparsed)"
        return f"Circuit('{title}')"


def open(filepath: str) -> Circuit:
    """Open a SPICE netlist file.

    Args:
        filepath: Path to .cir / .spice / .net file.

    Returns:
        Circuit object ready for simulation.
    """
    with builtins_open(filepath, "r") as f:
        text = f.read()
    return Circuit(text, filepath=filepath)


# Keep a reference to built-in open before we shadow it
import builtins as _builtins
builtins_open = _builtins.open


def from_string(netlist: str) -> Circuit:
    """Create a Circuit from a netlist string.

    Args:
        netlist: SPICE netlist text.

    Returns:
        Circuit object ready for simulation.
    """
    return Circuit(netlist)
