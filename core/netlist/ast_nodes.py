"""AST Node Types for SPICE Netlists.

Defines the abstract syntax tree nodes produced by the parser:
- ComponentNode: resistors, capacitors, transistors, sources, etc.
- DirectiveNode: simulation commands (.tran, .ac, .dc, .op, etc.)
- ModelNode: .model definitions
- SubcircuitNode: .subckt / .ends blocks
- ExpressionNode: {expression} values with parameter references
- ParamNode: .param key=value definitions

Reference: CircuitForge Pro SRD - Netlist Module
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ASTNode:
    """Base class for all AST nodes."""
    line: int = 0

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(L{self.line})"


@dataclass
class ExpressionNode(ASTNode):
    """A parameter expression enclosed in curly braces.

    Example: {R1_val * 2}
    """
    expression: str = ""
    resolved_value: Optional[float] = None

    def resolve(self, params: dict[str, float]) -> float:
        """Evaluate the expression with the given parameter namespace."""
        import math
        safe_ns: dict[str, Any] = {
            "abs": abs, "sqrt": math.sqrt, "sin": math.sin,
            "cos": math.cos, "tan": math.tan, "exp": math.exp,
            "log": math.log, "log10": math.log10, "pow": pow,
            "pi": math.pi, "e": math.e,
            "min": min, "max": max,
        }
        safe_ns.update(params)
        try:
            self.resolved_value = float(eval(self.expression, {"__builtins__": {}}, safe_ns))
        except Exception as exc:
            raise ValueError(
                f"Cannot evaluate expression '{self.expression}': {exc}"
            ) from exc
        return self.resolved_value


@dataclass
class ParamNode(ASTNode):
    """A .param definition: .param name=value."""
    name: str = ""
    value_str: str = ""
    resolved_value: Optional[float] = None

    def resolve(self, params: dict[str, float]) -> float:
        """Resolve the parameter value (may be an expression)."""
        from core.netlist.tokenizer import parse_eng_value
        # Try plain numeric first
        try:
            self.resolved_value = parse_eng_value(self.value_str)
            return self.resolved_value
        except ValueError:
            pass
        # Try expression evaluation
        expr_node = ExpressionNode(expression=self.value_str, line=self.line)
        self.resolved_value = expr_node.resolve(params)
        return self.resolved_value


@dataclass
class ComponentNode(ASTNode):
    """A circuit component instance.

    Attributes:
        name: Instance name (e.g. "R1", "C2", "V1")
        prefix: Component type letter (R, C, L, D, Q, M, V, I, ...)
        nodes: List of node names this component connects to
        value: Numeric value (resistance, capacitance, etc.) or None
        value_expr: Expression node if value is parameterized
        model_name: Name of .model to use (for semiconductors)
        params: Additional instance parameters (key=value pairs)
        source_type: Source function type (DC, SINE, PULSE, etc.)
        source_params: Source function parameters
    """
    name: str = ""
    prefix: str = ""
    nodes: list[str] = field(default_factory=list)
    value: Optional[float] = None
    value_expr: Optional[ExpressionNode] = None
    model_name: Optional[str] = None
    params: dict[str, Any] = field(default_factory=dict)
    source_type: Optional[str] = None
    source_params: list[Any] = field(default_factory=list)


@dataclass
class DirectiveNode(ASTNode):
    """A SPICE dot directive / simulation command.

    Attributes:
        name: Directive name (e.g. ".tran", ".ac")
        args: Positional arguments
        params: Named parameters (key=value)
    """
    name: str = ""
    args: list[str] = field(default_factory=list)
    params: dict[str, str] = field(default_factory=dict)


@dataclass
class ModelNode(ASTNode):
    """A .model definition.

    Attributes:
        name: Model name
        model_type: Type string (NPN, PNP, NMOS, PMOS, D, etc.)
        params: Model parameters
    """
    name: str = ""
    model_type: str = ""
    params: dict[str, float] = field(default_factory=dict)


@dataclass
class SubcircuitNode(ASTNode):
    """A .subckt / .ends block.

    Attributes:
        name: Subcircuit name
        ports: External port node names
        components: Component nodes inside the subcircuit
        directives: Directives inside the subcircuit
        models: Models defined inside the subcircuit
        params: Default parameter values
    """
    name: str = ""
    ports: list[str] = field(default_factory=list)
    components: list[ComponentNode] = field(default_factory=list)
    directives: list[DirectiveNode] = field(default_factory=list)
    models: list[ModelNode] = field(default_factory=list)
    params: dict[str, str] = field(default_factory=dict)
