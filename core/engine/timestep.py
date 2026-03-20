"""Adaptive Timestep Controller for Transient Analysis.

Controls the simulation timestep based on:
1. User-specified maximum timestep (dtmax)
2. Local Truncation Error (LTE) estimation
3. Source breakpoint proximity (PULSE, PWL edges)

The controller ensures accuracy by reducing the timestep near fast
transients and breakpoints, and increasing it during slow regions.

Reference: SRD REQ-SIM-003, SPICE timestep control algorithms
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TimestepState:
    """Tracks timestep controller state across simulation."""
    h: float                     # Current timestep
    h_prev: float = 0.0         # Previous timestep
    lte_estimate: float = 0.0   # Last LTE estimate
    rejected: bool = False       # Whether last step was rejected
    step_count: int = 0          # Total accepted steps
    reject_count: int = 0        # Total rejected steps


class AdaptiveTimestepController:
    """Adaptive timestep controller with LTE estimation and breakpoint handling.

    Algorithm:
        1. Compute LTE-based timestep from solution difference between
           trapezoidal and backward-Euler (or between two orders).
        2. Clamp to user max timestep (dtmax).
        3. If near a source breakpoint, reduce to hit it exactly.
        4. Apply safety factor and growth limiter.
    """

    def __init__(
        self,
        tstep: float,
        tstop: float,
        tstart: float = 0.0,
        dtmax: float = 0.0,
        reltol: float = 1e-3,
        trtol: float = 1.0,
        breakpoints: Optional[list[float]] = None,
    ):
        """
        Args:
            tstep: Suggested output timestep (also initial internal step).
            tstop: Simulation end time.
            tstart: Simulation start time for output (internal sim starts at 0).
            dtmax: Maximum allowed timestep (0 = auto = tstop/50).
            reltol: Relative tolerance for LTE.
            trtol: Transient tolerance factor (from .options).
            breakpoints: Sorted list of source breakpoint times.
        """
        self.tstep = tstep
        self.tstop = tstop
        self.tstart = tstart
        self.reltol = reltol
        self.trtol = trtol

        # Maximum timestep
        if dtmax > 0:
            self.dtmax = dtmax
        else:
            self.dtmax = tstop / 50.0

        # Minimum timestep (prevent infinitely small steps)
        self.dtmin = max(tstop * 1e-9, 1e-15)

        # Breakpoints from sources (PULSE edges, PWL corners, etc.)
        self._breakpoints: list[float] = sorted(breakpoints or [])
        self._bp_index: int = 0  # Current breakpoint index

        # Safety factor for timestep adjustment
        self._safety = 0.8
        # Maximum growth factor per step
        self._max_growth = 2.0

        # State
        self.state = TimestepState(h=min(tstep, self.dtmax))

    def initial_timestep(self) -> float:
        """Return the initial timestep for the simulation."""
        h0 = min(self.tstep, self.dtmax)
        # Check if a breakpoint is very close to t=0
        h0 = self._clamp_to_breakpoint(0.0, h0)
        self.state.h = h0
        return h0

    def next_timestep(
        self,
        t: float,
        h_current: float,
        x_current: Optional[list[float]] = None,
        x_prev: Optional[list[float]] = None,
        x_prev2: Optional[list[float]] = None,
        converged: bool = True,
    ) -> float:
        """Compute the next timestep after a successful or failed step.

        Args:
            t: Current simulation time (after the step if converged).
            h_current: Timestep that was just used.
            x_current: Solution vector at current time.
            x_prev: Solution vector at previous time.
            x_prev2: Solution vector two steps back (for LTE).
            converged: Whether Newton-Raphson converged.

        Returns:
            Next timestep to use.
        """
        if not converged:
            # NR failed: halve the timestep
            self.state.rejected = True
            self.state.reject_count += 1
            h_new = h_current * 0.5
            h_new = max(h_new, self.dtmin)
            self.state.h_prev = self.state.h
            self.state.h = h_new
            return h_new

        # Step accepted
        self.state.rejected = False
        self.state.step_count += 1

        # Default: grow toward max timestep
        h_new = h_current * self._max_growth

        # LTE-based adjustment (if we have enough history)
        if x_current is not None and x_prev is not None and x_prev2 is not None:
            lte = self._estimate_lte(x_current, x_prev, x_prev2, h_current)
            self.state.lte_estimate = lte
            if lte > 0:
                h_lte = self._lte_timestep(h_current, lte)
                h_new = min(h_new, h_lte)

        # Clamp to max timestep
        h_new = min(h_new, self.dtmax)

        # Clamp to breakpoint proximity
        h_new = self._clamp_to_breakpoint(t, h_new)

        # Don't overshoot tstop
        if t + h_new > self.tstop:
            h_new = self.tstop - t

        # Minimum timestep
        h_new = max(h_new, self.dtmin)

        self.state.h_prev = self.state.h
        self.state.h = h_new
        return h_new

    def halve_timestep(self, h_current: float) -> float:
        """Halve the timestep (called when NR fails to converge).

        Returns:
            Halved timestep, clamped to dtmin.
        """
        h_new = max(h_current * 0.5, self.dtmin)
        self.state.h = h_new
        self.state.rejected = True
        self.state.reject_count += 1
        return h_new

    def _estimate_lte(
        self,
        x_current: list[float],
        x_prev: list[float],
        x_prev2: list[float],
        h: float,
    ) -> float:
        """Estimate Local Truncation Error using difference method.

        Uses the second difference of the solution as an LTE proxy:
            LTE ~ |x(n) - 2*x(n-1) + x(n-2)| / (h^2)

        This is proportional to the second derivative, which drives
        the truncation error for second-order methods.

        Returns:
            Maximum normalized LTE across all solution variables.
        """
        max_lte = 0.0
        for i in range(len(x_current)):
            xn = x_current[i]
            xn1 = x_prev[i]
            xn2 = x_prev2[i]

            # Second difference (proportional to x'')
            diff2 = abs(xn - 2.0 * xn1 + xn2)

            # Normalize by solution magnitude
            x_max = max(abs(xn), abs(xn1), 1e-20)
            lte_normalized = diff2 / (x_max * self.trtol + self.reltol)

            max_lte = max(max_lte, lte_normalized)

        return max_lte

    def _lte_timestep(self, h_current: float, lte: float) -> float:
        """Compute new timestep from LTE estimate.

        For a second-order method, LTE ~ h^3, so:
            h_new = h_current * safety * (tolerance / lte)^(1/3)
        """
        if lte <= 0:
            return h_current * self._max_growth

        # Target: keep LTE near the tolerance threshold
        tolerance = 1.0  # Already normalized in _estimate_lte
        ratio = tolerance / lte
        # Cube root for second-order method
        factor = self._safety * (ratio ** (1.0 / 3.0))
        # Clamp factor
        factor = min(factor, self._max_growth)
        factor = max(factor, 0.1)  # Don't shrink more than 10x

        return h_current * factor

    def _clamp_to_breakpoint(self, t: float, h: float) -> float:
        """Reduce timestep to land on or near a source breakpoint.

        If t + h would skip past a breakpoint, reduce h to hit it.
        After passing a breakpoint, use a small step for the transition.
        """
        if not self._breakpoints:
            return h

        # Advance breakpoint index past current time
        while (self._bp_index < len(self._breakpoints)
               and self._breakpoints[self._bp_index] <= t + self.dtmin):
            self._bp_index += 1

        if self._bp_index >= len(self._breakpoints):
            return h

        next_bp = self._breakpoints[self._bp_index]
        time_to_bp = next_bp - t

        if time_to_bp <= 0:
            return h

        if h >= time_to_bp:
            # Land exactly on the breakpoint
            return time_to_bp

        # If we're very close (within 1.5*h), split into two steps
        if h >= time_to_bp * 0.5:
            return time_to_bp * 0.5

        return h

    def add_breakpoints(self, breakpoints: list[float]) -> None:
        """Add additional breakpoints (e.g., from new sources discovered)."""
        self._breakpoints = sorted(set(self._breakpoints + breakpoints))
        # Reset index to find the right position
        self._bp_index = 0

    @property
    def info(self) -> dict:
        """Return controller statistics."""
        return {
            "accepted_steps": self.state.step_count,
            "rejected_steps": self.state.reject_count,
            "current_h": self.state.h,
            "last_lte": self.state.lte_estimate,
        }
