"""SPICE Directive Definitions and Handlers.

Covers all 25+ standard SPICE3 / ngspice dot directives with their
expected argument formats and validation rules.

Reference: CircuitForge Pro SRD - Netlist Module
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Optional


class DirectiveType(Enum):
    """Categories of SPICE directives."""
    ANALYSIS = auto()       # .tran, .ac, .dc, .op, .noise, .sens, .tf, .four
    PARAM = auto()          # .param
    MODEL = auto()          # .model
    SUBCIRCUIT = auto()     # .subckt, .ends
    OUTPUT = auto()         # .print, .plot, .save
    CONTROL = auto()        # .options, .temp, .global, .nodeset, .ic
    INCLUDE = auto()        # .include, .lib
    MEASURE = auto()        # .meas
    STEP = auto()           # .step
    FUNCTION = auto()       # .func
    END = auto()            # .end
    OTHER = auto()          # .control, .endc, etc.


@dataclass
class DirectiveSpec:
    """Specification for a single directive."""
    name: str
    dtype: DirectiveType
    min_args: int = 0
    max_args: Optional[int] = None      # None = unlimited
    description: str = ""
    has_named_params: bool = False


# ---- Directive registry ----

DIRECTIVE_SPECS: dict[str, DirectiveSpec] = {}


def _reg(name: str, dtype: DirectiveType, min_args: int = 0,
         max_args: Optional[int] = None, desc: str = "",
         has_named: bool = False) -> None:
    DIRECTIVE_SPECS[name.lower()] = DirectiveSpec(
        name=name, dtype=dtype, min_args=min_args,
        max_args=max_args, description=desc, has_named_params=has_named,
    )


# Analysis commands
_reg(".tran",    DirectiveType.ANALYSIS, 1, 4, "Transient analysis: .tran Tstep Tstop [Tstart [Tmax]]")
_reg(".ac",      DirectiveType.ANALYSIS, 3, 3, "AC analysis: .ac DEC|OCT|LIN Npts Fstart Fstop")
_reg(".dc",      DirectiveType.ANALYSIS, 3, 8, "DC sweep: .dc Src Start Stop Step [Src2 Start2 Stop2 Step2]")
_reg(".op",      DirectiveType.ANALYSIS, 0, 0, "Operating point analysis")
_reg(".noise",   DirectiveType.ANALYSIS, 2, 4, "Noise analysis: .noise V(out) Vsrc DEC|LIN Npts Fstart Fstop")
_reg(".sens",    DirectiveType.ANALYSIS, 1, 1, "Sensitivity analysis: .sens V(out)")
_reg(".tf",      DirectiveType.ANALYSIS, 2, 2, "Transfer function: .tf V(out) Vin")
_reg(".four",    DirectiveType.ANALYSIS, 2, None, "Fourier analysis: .four freq V(out) [V(out2) ...]")

# Parameter / model / subcircuit
_reg(".param",   DirectiveType.PARAM, 1, None, "Parameter definition", has_named=True)
_reg(".model",   DirectiveType.MODEL, 2, None, "Model definition: .model name type (params)")
_reg(".subckt",  DirectiveType.SUBCIRCUIT, 2, None, "Subcircuit start: .subckt name port1 [port2 ...]")
_reg(".ends",    DirectiveType.SUBCIRCUIT, 0, 1, "Subcircuit end")

# Output
_reg(".print",   DirectiveType.OUTPUT, 1, None, "Print output: .print TRAN V(out) I(R1)")
_reg(".plot",    DirectiveType.OUTPUT, 1, None, "Plot output")
_reg(".save",    DirectiveType.OUTPUT, 1, None, "Save signals: .save V(out) I(R1)")

# Control
_reg(".options", DirectiveType.CONTROL, 0, None, "Simulator options", has_named=True)
_reg(".temp",    DirectiveType.CONTROL, 1, None, "Temperature: .temp 27")
_reg(".global",  DirectiveType.CONTROL, 1, None, "Global nodes: .global 0 vdd")
_reg(".nodeset", DirectiveType.CONTROL, 1, None, "Initial node voltages", has_named=True)
_reg(".ic",      DirectiveType.CONTROL, 1, None, "Initial conditions", has_named=True)

# Include / library
_reg(".include", DirectiveType.INCLUDE, 1, 1, "Include file: .include filename")
_reg(".lib",     DirectiveType.INCLUDE, 1, 2, "Library: .lib filename [section]")

# Measure / step
_reg(".meas",    DirectiveType.MEASURE, 3, None, "Measurement: .meas TRAN result TRIG ... TARG ...")
_reg(".step",    DirectiveType.STEP, 3, None, "Parameter sweep: .step param Start Stop Step")

# Function
_reg(".func",    DirectiveType.FUNCTION, 2, None, "Function definition: .func name(args) {body}")

# End
_reg(".end",     DirectiveType.END, 0, 0, "End of netlist")

# Control block (ngspice)
_reg(".control", DirectiveType.OTHER, 0, 0, "Start control block")
_reg(".endc",    DirectiveType.OTHER, 0, 0, "End control block")


def get_directive_spec(name: str) -> Optional[DirectiveSpec]:
    """Look up the specification for a directive by name."""
    return DIRECTIVE_SPECS.get(name.lower())


def get_directive_type(name: str) -> DirectiveType:
    """Return the DirectiveType for a directive name."""
    spec = get_directive_spec(name)
    return spec.dtype if spec else DirectiveType.OTHER


def validate_directive_args(name: str, args: list[str]) -> list[str]:
    """Validate argument count for a directive. Returns list of warnings."""
    spec = get_directive_spec(name)
    if spec is None:
        return [f"Unknown directive: {name}"]
    warnings: list[str] = []
    n = len(args)
    if n < spec.min_args:
        warnings.append(
            f"{name} requires at least {spec.min_args} argument(s), got {n}"
        )
    if spec.max_args is not None and n > spec.max_args:
        warnings.append(
            f"{name} accepts at most {spec.max_args} argument(s), got {n}"
        )
    return warnings


def list_all_directives() -> list[str]:
    """Return sorted list of all recognized directive names."""
    return sorted(DIRECTIVE_SPECS.keys())
