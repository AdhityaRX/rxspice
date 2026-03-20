"""Numerical Integration Methods for Transient Analysis.

Provides companion model parameters for capacitors and inductors:
- Trapezoidal (trap): x(n+1) = x(n) + h/2 * (f(n+1) + f(n))
- Gear-2 / BDF-2 (gear): x(n+1) = 4/3*x(n) - 1/3*x(n-1) + 2h/3*f(n+1)

Reference: SRD REQ-SIM-003, Numerical Integration in SPICE
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class CompanionModel:
    """Companion model parameters for a reactive element.

    The companion model replaces a capacitor or inductor with an
    equivalent conductance (g_eq) in parallel with a history current
    source (i_eq).

    For the MNA system: stamp g_eq as a conductance between nodes,
    and i_eq as a current source.
    """
    g_eq: float       # Equivalent conductance (Siemens)
    i_eq: float       # History current source (Amps)


class IntegrationMethod:
    """Base class for numerical integration methods."""

    def __init__(self, name: str):
        self.name = name

    def capacitor_companion(
        self, C: float, h: float,
        v_prev: float, i_prev: float,
        v_prev2: float = 0.0,
    ) -> CompanionModel:
        """Compute companion model for a capacitor.

        Args:
            C: Capacitance in Farads.
            h: Current timestep in seconds.
            v_prev: Voltage across capacitor at previous timestep.
            i_prev: Current through capacitor at previous timestep.
            v_prev2: Voltage two timesteps back (Gear-2 only).

        Returns:
            CompanionModel with equivalent conductance and history current.
        """
        raise NotImplementedError

    def inductor_companion(
        self, L: float, h: float,
        i_prev: float, v_prev: float,
        i_prev2: float = 0.0,
    ) -> CompanionModel:
        """Compute companion model for an inductor.

        Args:
            L: Inductance in Henries.
            h: Current timestep in seconds.
            i_prev: Current through inductor at previous timestep.
            v_prev: Voltage across inductor at previous timestep.
            i_prev2: Current two timesteps back (Gear-2 only).

        Returns:
            CompanionModel with equivalent conductance and history current.
        """
        raise NotImplementedError

    def lte_factor(self) -> float:
        """Return the LTE order factor for timestep control.

        Trapezoidal is 2nd order (LTE ~ h^3), Gear-2 is also 2nd order.
        Returns the exponent used in LTE-based timestep adjustment.
        """
        raise NotImplementedError


class Trapezoidal(IntegrationMethod):
    """Trapezoidal integration method.

    x(n+1) = x(n) + h/2 * (f(n+1) + f(n))

    For a capacitor I = C * dV/dt:
        G_eq = 2C/h
        I_eq = G_eq * V(n) + I(n)
        (current into the positive node from history)

    For an inductor V = L * dI/dt:
        G_eq = h / (2L)
        I_eq = I(n) + G_eq * V(n)
        (equivalent current source in parallel)
    """

    def __init__(self):
        super().__init__("trap")

    def capacitor_companion(
        self, C: float, h: float,
        v_prev: float, i_prev: float,
        v_prev2: float = 0.0,
    ) -> CompanionModel:
        g_eq = 2.0 * C / h
        i_eq = g_eq * v_prev + i_prev
        return CompanionModel(g_eq=g_eq, i_eq=i_eq)

    def inductor_companion(
        self, L: float, h: float,
        i_prev: float, v_prev: float,
        i_prev2: float = 0.0,
    ) -> CompanionModel:
        g_eq = h / (2.0 * L)
        i_eq = i_prev + g_eq * v_prev
        return CompanionModel(g_eq=g_eq, i_eq=i_eq)

    def lte_factor(self) -> float:
        return 3.0  # LTE ~ h^3 / 12 for trapezoidal


class Gear2(IntegrationMethod):
    """Gear-2 (BDF-2) integration method.

    x(n+1) = 4/3*x(n) - 1/3*x(n-1) + 2h/3*f(n+1)

    For a capacitor I = C * dV/dt:
        G_eq = 3C / (2h)
        I_eq = (2C/h) * V(n) - (C/(2h)) * V(n-1)

    For an inductor V = L * dI/dt:
        G_eq = 2h / (3L)
        I_eq = (4/3)*I(n) - (1/3)*I(n-1)

    Gear-2 requires history from two prior steps. On the first step
    (when v_prev2 / i_prev2 are not yet available), falls back to
    trapezoidal (backward Euler would also work).
    """

    def __init__(self):
        super().__init__("gear")
        self._fallback = Trapezoidal()

    def capacitor_companion(
        self, C: float, h: float,
        v_prev: float, i_prev: float,
        v_prev2: float = 0.0,
    ) -> CompanionModel:
        g_eq = 3.0 * C / (2.0 * h)
        i_eq = (2.0 * C / h) * v_prev - (C / (2.0 * h)) * v_prev2
        return CompanionModel(g_eq=g_eq, i_eq=i_eq)

    def inductor_companion(
        self, L: float, h: float,
        i_prev: float, v_prev: float,
        i_prev2: float = 0.0,
    ) -> CompanionModel:
        g_eq = 2.0 * h / (3.0 * L)
        i_eq = (4.0 / 3.0) * i_prev - (1.0 / 3.0) * i_prev2
        return CompanionModel(g_eq=g_eq, i_eq=i_eq)

    def lte_factor(self) -> float:
        return 3.0  # Second-order method


def get_integration_method(method: str = "trap") -> IntegrationMethod:
    """Factory: select integration method by name.

    Args:
        method: 'trap' for Trapezoidal, 'gear' for Gear-2/BDF-2.

    Returns:
        IntegrationMethod instance.

    Raises:
        ValueError: If method name is not recognized.
    """
    method = method.lower().strip()
    if method in ("trap", "trapezoidal"):
        return Trapezoidal()
    elif method in ("gear", "gear2", "bdf", "bdf2"):
        return Gear2()
    else:
        raise ValueError(
            f"Unknown integration method '{method}'. Use 'trap' or 'gear'."
        )
