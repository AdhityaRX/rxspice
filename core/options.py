"""SPICE Simulator Options.

Handles .options directive parameters that control solver behavior.
Reference: SRD Table 5 (Simulator options)
"""

from dataclasses import dataclass, field


@dataclass
class SimulatorOptions:
    """Global simulator options controlled via .options directive."""

    # Convergence
    reltol: float = 0.001          # Relative error tolerance
    abstol: float = 1e-12          # Absolute current tolerance (A)
    vntol: float = 1e-6            # Absolute voltage tolerance (V)
    gmin: float = 1e-12            # Minimum PN junction conductance (S)
    trtol: float = 1.0             # Transient tolerance factor

    # Integration method
    method: str = "trap"           # trap | gear | bdf

    # Iteration limits
    itl1: int = 100                # DC operating point iteration limit
    itl2: int = 50                 # DC transfer curve iteration limit
    itl4: int = 10                 # Transient timepoint iteration limit

    # Timestep
    maxstep: float = 0.0           # Max timestep (0 = auto)

    # Output
    plotwinsize: int = 0           # Waveform compression (0=off)
    numdgt: int = 15               # Output significant digits

    # Performance
    threads: int = 0               # CPU threads (0=auto)
    gpu: str = "auto"              # GPU: on | off | auto
    solver: str = "normal"         # normal | alternate | auto

    # Temperature
    temp: float = 27.0             # Default temperature (°C)
    tnom: float = 27.0             # Nominal temperature for models (°C)

    def update(self, **kwargs) -> None:
        """Update options from keyword arguments."""
        for key, value in kwargs.items():
            key_lower = key.lower()
            if hasattr(self, key_lower):
                expected_type = type(getattr(self, key_lower))
                setattr(self, key_lower, expected_type(value))
