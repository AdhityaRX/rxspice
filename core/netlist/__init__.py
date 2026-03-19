"""CircuitForge Pro — SPICE Netlist Module.

Provides parsing, validation, and generation of SPICE netlists.

Usage:
    from core.netlist import NetlistParser, NetlistValidator, NetlistGenerator

    parser = NetlistParser()
    circuit = parser.parse(netlist_text)

    validator = NetlistValidator()
    result = validator.validate(circuit)

    generator = NetlistGenerator()
    output = generator.generate(circuit)
"""

from core.netlist.tokenizer import Tokenizer, Token, TokenType, parse_eng_value
from core.netlist.ast_nodes import (
    ComponentNode, DirectiveNode, ModelNode, SubcircuitNode,
    ExpressionNode, ParamNode,
)
from core.netlist.parser import NetlistParser, Circuit, ParseError
from core.netlist.validator import NetlistValidator, ValidationResult
from core.netlist.generator import NetlistGenerator
from core.netlist.directives import (
    DirectiveSpec, DirectiveType, get_directive_spec,
    get_directive_type, list_all_directives,
)

__all__ = [
    # Parser
    "NetlistParser",
    "Circuit",
    "ParseError",
    # Tokenizer
    "Tokenizer",
    "Token",
    "TokenType",
    "parse_eng_value",
    # AST nodes
    "ComponentNode",
    "DirectiveNode",
    "ModelNode",
    "SubcircuitNode",
    "ExpressionNode",
    "ParamNode",
    # Validator
    "NetlistValidator",
    "ValidationResult",
    # Generator
    "NetlistGenerator",
    # Directives
    "DirectiveSpec",
    "DirectiveType",
    "get_directive_spec",
    "get_directive_type",
    "list_all_directives",
]
