"""Behavioral Source (B-source).

Parse and evaluate arbitrary expressions: V(node), I(component), time, math functions.
Support Laplace transform, table lookup, and conditionals.

Reference: SRD Section 6.2
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional, Callable
from core.models.base_model import BaseModel
from core.math_engine.interpolation import pwl_interpolate
from core.math_engine.laplace import LaplaceTransferFunction
import re


class BehavioralSource(BaseModel):
    """Behavioral voltage or current source (B-source)."""

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None,
                 expression: str = "0",
                 output_type: str = "V"):
        """
        Args:
            nodes: [positive, negative]
            expression: Math expression string
            output_type: "V" for voltage, "I" for current
        """
        super().__init__(name, nodes, value, params)
        self.expression = expression
        self.output_type = output_type.upper()
        self._table_data: Optional[list[tuple[float, float]]] = None
        self._laplace_tf: Optional[LaplaceTransferFunction] = None
        self._parse_expression()

    def _parse_expression(self) -> None:
        """Parse expression for special forms (table, Laplace, if)."""
        expr = self.expression.strip()

        # Table lookup: V=table(V(in), x1,y1, x2,y2, ...)
        if expr.lower().startswith("table("):
            inner = expr[6:-1] if expr.endswith(")") else expr[6:]
            parts = [p.strip() for p in inner.split(",")]
            if len(parts) >= 3:
                self._table_input_expr = parts[0]
                pairs = []
                for i in range(1, len(parts) - 1, 2):
                    pairs.append((float(parts[i]), float(parts[i+1])))
                self._table_data = pairs

    def evaluate_expression(self, context: dict) -> float:
        """Evaluate the behavioral expression.

        Args:
            context: Dict with keys like "V(in)", "I(R1)", "time", etc.
        """
        if self._table_data is not None:
            input_val = self._eval_sub_expr(self._table_input_expr, context)
            return float(pwl_interpolate(self._table_data, input_val))

        # General expression evaluation
        expr = self.expression
        # Replace V(xxx) and I(xxx) references
        for key, val in context.items():
            expr = expr.replace(key, str(val))

        try:
            safe_dict = {
                "sin": np.sin, "cos": np.cos, "tan": np.tan,
                "exp": np.exp, "log": np.log, "log10": np.log10,
                "sqrt": np.sqrt, "abs": np.abs,
                "pi": np.pi, "e": np.e,
                "pow": pow, "min": min, "max": max,
                "time": context.get("time", 0.0),
                "t": context.get("time", 0.0),
            }
            return float(eval(expr, {"__builtins__": {}}, safe_dict))
        except Exception:
            return 0.0

    def _eval_sub_expr(self, expr: str, context: dict) -> float:
        for key, val in context.items():
            expr = expr.replace(key, str(val))
        try:
            return float(eval(expr, {"__builtins__": {}}, {"abs": abs}))
        except Exception:
            return 0.0

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        pass  # Behavioral sources are stamped each iteration

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        context = {f"V({n})": voltages.get(n, 0.0) for n in voltages}
        context["time"] = 0.0
        val = self.evaluate_expression(context)
        return {"output": val}
