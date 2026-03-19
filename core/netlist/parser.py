"""SPICE Netlist Parser.

Reads .cir / .spice / .net files and builds an AST, resolves parameters,
and returns a Circuit object ready for simulation setup.

Reference: CircuitForge Pro SRD - Netlist Module
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional

from core.netlist.tokenizer import Tokenizer, Token, TokenType, parse_eng_value
from core.netlist.ast_nodes import (
    ComponentNode, DirectiveNode, ModelNode, SubcircuitNode,
    ExpressionNode, ParamNode,
)
from core.netlist.directives import get_directive_type, DirectiveType


# ---- Component node-count lookup ----

# Minimum number of connection nodes by component prefix letter.
_COMPONENT_NODE_COUNTS: dict[str, int] = {
    "r": 2, "c": 2, "l": 2,    # two-terminal
    "d": 2,                      # diode
    "q": 3, "j": 3,             # BJT, JFET
    "m": 4,                      # MOSFET (D G S B)
    "v": 2, "i": 2,             # independent sources
    "e": 4, "f": 2, "g": 4, "h": 2,  # controlled sources
    "b": 2,                      # behavioral source
    "x": 2,                      # subcircuit instance (variable)
    "k": 0,                      # mutual inductance (special)
    "s": 4, "w": 2,             # switches
    "t": 4,                      # transmission line
}


@dataclass
class Circuit:
    """Top-level representation of a parsed SPICE netlist.

    Attributes:
        title: First line of the netlist (SPICE convention)
        components: All component instances
        directives: Simulation and control directives
        models: .model definitions
        subcircuits: .subckt blocks
        params: Resolved .param values
        raw_params: Raw ParamNode objects before resolution
        nodes: Set of all unique node names
        warnings: Non-fatal parse warnings
    """
    title: str = ""
    components: list[ComponentNode] = field(default_factory=list)
    directives: list[DirectiveNode] = field(default_factory=list)
    models: list[ModelNode] = field(default_factory=list)
    subcircuits: list[SubcircuitNode] = field(default_factory=list)
    params: dict[str, float] = field(default_factory=dict)
    raw_params: list[ParamNode] = field(default_factory=list)
    nodes: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)

    def get_component(self, name: str) -> Optional[ComponentNode]:
        """Look up a component by instance name (case-insensitive)."""
        lower = name.lower()
        for c in self.components:
            if c.name.lower() == lower:
                return c
        return None

    def get_model(self, name: str) -> Optional[ModelNode]:
        """Look up a model by name (case-insensitive)."""
        lower = name.lower()
        for m in self.models:
            if m.name.lower() == lower:
                return m
        return None

    def get_subcircuit(self, name: str) -> Optional[SubcircuitNode]:
        lower = name.lower()
        for s in self.subcircuits:
            if s.name.lower() == lower:
                return s
        return None


class ParseError(Exception):
    """Raised when the parser encounters an unrecoverable error."""
    def __init__(self, message: str, line: int = 0):
        self.line = line
        super().__init__(f"Line {line}: {message}" if line else message)


class NetlistParser:
    """Full SPICE netlist parser.

    Usage:
        parser = NetlistParser()
        circuit = parser.parse(netlist_text)
        # or
        circuit = parser.parse_file("circuit.cir")
    """

    def __init__(self) -> None:
        self._tokens: list[Token] = []
        self._pos: int = 0
        self._circuit: Circuit = Circuit()

    # ---- Public API ----

    def parse(self, text: str) -> Circuit:
        """Parse a SPICE netlist string and return a Circuit."""
        self._circuit = Circuit()

        # In standard SPICE, the very first line is the title (even if it
        # starts with * or looks like a comment).  Extract it before tokenizing.
        raw_lines = text.replace("\r\n", "\n").split("\n")
        first_line = ""
        rest_text = text
        for i, line in enumerate(raw_lines):
            stripped = line.strip()
            if stripped:
                first_line = stripped
                # Remove the title line from text passed to tokenizer
                rest_text = "\n".join(raw_lines[i + 1:])
                break

        if first_line.startswith("*"):
            self._circuit.title = first_line[1:].strip()
        elif first_line.startswith(";"):
            self._circuit.title = first_line[1:].strip()
        elif not first_line.startswith(".") and not (
            first_line and first_line[0].upper() in "RCLDJQMVIEFGHBKSTXW"
        ):
            self._circuit.title = first_line
        else:
            # First line is a component or directive — no title
            rest_text = text

        tokenizer = Tokenizer(rest_text)
        self._tokens = tokenizer.tokenize()
        self._pos = 0
        self._parse_netlist()
        self._resolve_params()
        self._resolve_component_expressions()
        self._collect_nodes()
        return self._circuit

    def parse_file(self, filepath: str) -> Circuit:
        """Read and parse a SPICE netlist file."""
        with open(filepath, "r") as f:
            text = f.read()
        return self.parse(text)

    # ---- Token navigation ----

    def _peek(self) -> Token:
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return Token(TokenType.EOF, "")

    def _advance(self) -> Token:
        tok = self._peek()
        self._pos += 1
        return tok

    def _skip_newlines(self) -> None:
        while self._peek().type == TokenType.NEWLINE:
            self._advance()

    def _consume_to_newline(self) -> list[Token]:
        """Consume all tokens up to (but not including) the next NEWLINE/EOF."""
        toks: list[Token] = []
        while self._peek().type not in (TokenType.NEWLINE, TokenType.EOF):
            toks.append(self._advance())
        return toks

    # ---- Top-level parsing ----

    def _parse_netlist(self) -> None:
        """Parse the entire token stream."""
        self._skip_newlines()

        # First non-comment line is traditionally the title
        if self._peek().type not in (TokenType.DOT_COMMAND, TokenType.END, TokenType.EOF):
            first_tok = self._peek()
            if first_tok.type == TokenType.COMPONENT_ID:
                # No title line — proceed directly
                pass
            else:
                # Collect title tokens
                title_parts: list[str] = []
                while self._peek().type not in (TokenType.NEWLINE, TokenType.EOF):
                    title_parts.append(self._advance().value)
                self._circuit.title = " ".join(title_parts)
                self._skip_newlines()

        while self._peek().type != TokenType.EOF:
            self._skip_newlines()
            tok = self._peek()

            if tok.type == TokenType.EOF:
                break
            elif tok.type == TokenType.END:
                self._advance()
                self._consume_to_newline()
                break
            elif tok.type == TokenType.DOT_COMMAND:
                self._parse_directive()
            elif tok.type == TokenType.COMPONENT_ID:
                self._parse_component()
            elif tok.type == TokenType.NEWLINE:
                self._advance()
            else:
                # Try to handle as title or skip
                self._consume_to_newline()
                self._skip_newlines()

    # ---- Component parsing ----

    def _parse_component(self) -> None:
        """Parse a component instance line."""
        id_tok = self._advance()
        name = id_tok.value
        prefix = name[0].lower()
        lineno = id_tok.line

        remaining = self._consume_to_newline()
        if not remaining:
            self._circuit.warnings.append(f"Line {lineno}: Empty component line for {name}")
            return

        node = ComponentNode(name=name, prefix=prefix, line=lineno)

        # Determine expected node count
        min_nodes = _COMPONENT_NODE_COUNTS.get(prefix, 2)

        # For subcircuit instances (X), we need special handling
        if prefix == "x":
            self._parse_subcircuit_instance(node, remaining)
        elif prefix in ("v", "i"):
            self._parse_source(node, remaining, min_nodes)
        elif prefix in ("q", "j", "m", "d"):
            self._parse_semiconductor(node, remaining, min_nodes)
        elif prefix == "k":
            self._parse_mutual_inductance(node, remaining)
        else:
            self._parse_passive(node, remaining, min_nodes)

        self._circuit.components.append(node)

    def _parse_passive(self, node: ComponentNode, tokens: list[Token], min_nodes: int) -> None:
        """Parse a passive component (R, C, L, etc.)."""
        # First min_nodes tokens are node names
        idx = 0
        for i in range(min(min_nodes, len(tokens))):
            node.nodes.append(tokens[i].value)
            idx = i + 1

        # Remaining: value and optional params
        if idx < len(tokens):
            val_tok = tokens[idx]
            if val_tok.type == TokenType.EXPRESSION:
                node.value_expr = ExpressionNode(expression=val_tok.value, line=node.line)
            else:
                try:
                    node.value = parse_eng_value(val_tok.value)
                except ValueError:
                    # Might be a model name
                    node.model_name = val_tok.value
            idx += 1

        # Remaining key=value params
        self._parse_inline_params(node.params, tokens[idx:])

    def _parse_source(self, node: ComponentNode, tokens: list[Token], min_nodes: int) -> None:
        """Parse a voltage or current source."""
        idx = 0
        for i in range(min(min_nodes, len(tokens))):
            node.nodes.append(tokens[i].value)
            idx = i + 1

        if idx >= len(tokens):
            return

        # Check for source function: DC value, SINE(...), PULSE(...), etc.
        val_tok = tokens[idx]

        # Check for source type keyword
        upper = val_tok.value.upper()
        if upper in ("DC", "AC", "SINE", "PULSE", "EXP", "SFFM", "PWL", "NOISE", "CHIRP", "ARB"):
            node.source_type = upper
            idx += 1
            # Collect parameters (may be in parentheses)
            self._collect_source_params(node, tokens[idx:])
        else:
            # Plain DC value
            node.source_type = "DC"
            if val_tok.type == TokenType.EXPRESSION:
                node.value_expr = ExpressionNode(expression=val_tok.value, line=node.line)
            else:
                try:
                    node.value = parse_eng_value(val_tok.value)
                except ValueError:
                    node.source_type = val_tok.value.upper()
                    idx += 1
                    self._collect_source_params(node, tokens[idx:])

    def _collect_source_params(self, node: ComponentNode, tokens: list[Token]) -> None:
        """Collect source function parameters from tokens, handling parentheses."""
        in_parens = False
        for tok in tokens:
            if tok.type == TokenType.LPAREN:
                in_parens = True
                continue
            if tok.type == TokenType.RPAREN:
                in_parens = False
                continue
            if tok.type == TokenType.COMMA:
                continue
            if tok.type in (TokenType.ENG_VALUE, TokenType.NUMBER, TokenType.NODE_NAME,
                            TokenType.EXPRESSION, TokenType.IDENTIFIER):
                if tok.type == TokenType.EXPRESSION:
                    node.source_params.append(tok.value)
                else:
                    try:
                        node.source_params.append(parse_eng_value(tok.value))
                    except ValueError:
                        node.source_params.append(tok.value)

    def _parse_semiconductor(self, node: ComponentNode, tokens: list[Token], min_nodes: int) -> None:
        """Parse a semiconductor device (D, Q, J, M)."""
        idx = 0
        for i in range(min(min_nodes, len(tokens))):
            node.nodes.append(tokens[i].value)
            idx = i + 1

        # Next token should be model name
        if idx < len(tokens):
            node.model_name = tokens[idx].value
            idx += 1

        # Remaining params
        self._parse_inline_params(node.params, tokens[idx:])

    def _parse_mutual_inductance(self, node: ComponentNode, tokens: list[Token]) -> None:
        """Parse K (mutual inductance): K1 L1 L2 0.99."""
        for tok in tokens:
            if tok.type in (TokenType.ENG_VALUE, TokenType.NUMBER):
                try:
                    node.value = parse_eng_value(tok.value)
                except ValueError:
                    node.nodes.append(tok.value)
            else:
                node.nodes.append(tok.value)

    def _parse_subcircuit_instance(self, node: ComponentNode, tokens: list[Token]) -> None:
        """Parse X (subcircuit instance): X1 n1 n2 ... subckt_name [params]."""
        # All tokens up to the last non-param token are nodes, last is subckt name
        # We need to figure out where nodes end and subckt name begins
        # Heuristic: walk backwards from end, skip key=value pairs, the first
        # non-param token is the subcircuit name
        param_start = len(tokens)
        i = len(tokens) - 1
        while i >= 0:
            # Check for key=value: token EQUALS token
            if i >= 2 and tokens[i - 1].type == TokenType.EQUALS:
                node.params[tokens[i - 2].value] = tokens[i].value
                param_start = i - 2
                i -= 3
            else:
                break

        if param_start > 0:
            node.model_name = tokens[param_start - 1].value
            for j in range(param_start - 1):
                node.nodes.append(tokens[j].value)

    def _parse_inline_params(self, params: dict[str, Any], tokens: list[Token]) -> None:
        """Parse key=value pairs from remaining tokens."""
        i = 0
        while i < len(tokens):
            if i + 2 < len(tokens) and tokens[i + 1].type == TokenType.EQUALS:
                params[tokens[i].value] = tokens[i + 2].value
                i += 3
            else:
                i += 1

    # ---- Directive parsing ----

    def _parse_directive(self) -> None:
        """Parse a dot directive."""
        cmd_tok = self._advance()
        cmd_name = cmd_tok.value.lower()
        lineno = cmd_tok.line

        dtype = get_directive_type(cmd_name)

        if dtype == DirectiveType.MODEL:
            self._parse_model(lineno)
        elif dtype == DirectiveType.SUBCIRCUIT:
            if cmd_name == ".subckt":
                self._parse_subcircuit(lineno)
            else:
                # .ends — consume remaining
                self._consume_to_newline()
        elif dtype == DirectiveType.PARAM:
            self._parse_param(lineno)
        elif dtype == DirectiveType.END:
            self._consume_to_newline()
        else:
            # Generic directive
            remaining = self._consume_to_newline()
            args: list[str] = []
            params: dict[str, str] = {}
            i = 0
            while i < len(remaining):
                tok = remaining[i]
                # Check for key=value
                if (i + 2 < len(remaining) and
                        remaining[i + 1].type == TokenType.EQUALS):
                    params[tok.value] = remaining[i + 2].value
                    i += 3
                elif tok.type in (TokenType.LPAREN, TokenType.RPAREN, TokenType.COMMA):
                    i += 1
                else:
                    args.append(tok.value)
                    i += 1

            directive = DirectiveNode(
                name=cmd_name, args=args, params=params, line=lineno
            )
            self._circuit.directives.append(directive)

    def _parse_model(self, lineno: int) -> None:
        """Parse a .model directive."""
        remaining = self._consume_to_newline()
        if len(remaining) < 2:
            self._circuit.warnings.append(f"Line {lineno}: .model requires name and type")
            return

        model = ModelNode(
            name=remaining[0].value,
            model_type=remaining[1].value,
            line=lineno,
        )

        # Parse model parameters (may be in parentheses)
        i = 2
        while i < len(remaining):
            tok = remaining[i]
            if tok.type in (TokenType.LPAREN, TokenType.RPAREN, TokenType.COMMA):
                i += 1
                continue
            if (i + 2 < len(remaining) and
                    remaining[i + 1].type == TokenType.EQUALS):
                try:
                    model.params[tok.value] = parse_eng_value(remaining[i + 2].value)
                except ValueError:
                    model.params[tok.value] = float('nan')
                i += 3
            else:
                i += 1

        self._circuit.models.append(model)

    def _parse_subcircuit(self, lineno: int) -> None:
        """Parse a .subckt ... .ends block."""
        remaining = self._consume_to_newline()
        if not remaining:
            self._circuit.warnings.append(f"Line {lineno}: .subckt requires a name")
            return

        subckt = SubcircuitNode(name=remaining[0].value, line=lineno)

        # Remaining tokens on .subckt line are port names (and possibly params)
        i = 1
        while i < len(remaining):
            tok = remaining[i]
            if (i + 2 < len(remaining) and
                    remaining[i + 1].type == TokenType.EQUALS):
                subckt.params[tok.value] = remaining[i + 2].value
                i += 3
            else:
                subckt.ports.append(tok.value)
                i += 1

        # Parse body until .ends
        self._skip_newlines()
        while self._peek().type != TokenType.EOF:
            tok = self._peek()
            if tok.type == TokenType.DOT_COMMAND and tok.value.lower() == ".ends":
                self._advance()
                self._consume_to_newline()
                break
            elif tok.type == TokenType.DOT_COMMAND:
                # Save current circuit state, parse directive, move to subckt
                old_directives = self._circuit.directives
                old_models = self._circuit.models
                self._circuit.directives = []
                self._circuit.models = []
                self._parse_directive()
                subckt.directives.extend(self._circuit.directives)
                subckt.models.extend(self._circuit.models)
                self._circuit.directives = old_directives
                self._circuit.models = old_models
            elif tok.type == TokenType.COMPONENT_ID:
                old_components = self._circuit.components
                self._circuit.components = []
                self._parse_component()
                subckt.components.extend(self._circuit.components)
                self._circuit.components = old_components
            elif tok.type == TokenType.NEWLINE:
                self._advance()
            else:
                self._consume_to_newline()
                self._skip_newlines()

        self._circuit.subcircuits.append(subckt)

    def _parse_param(self, lineno: int) -> None:
        """Parse .param key=value [key2=value2 ...]."""
        remaining = self._consume_to_newline()
        i = 0
        while i < len(remaining):
            if (i + 2 < len(remaining) and
                    remaining[i + 1].type == TokenType.EQUALS):
                pnode = ParamNode(
                    name=remaining[i].value,
                    value_str=remaining[i + 2].value,
                    line=lineno,
                )
                self._circuit.raw_params.append(pnode)
                i += 3
            else:
                i += 1

    # ---- Parameter resolution ----

    def _resolve_params(self) -> None:
        """Resolve all .param values in dependency order."""
        resolved: dict[str, float] = {}
        unresolved = list(self._circuit.raw_params)

        max_iterations = len(unresolved) + 1
        for _ in range(max_iterations):
            still_unresolved: list[ParamNode] = []
            for p in unresolved:
                try:
                    val = p.resolve(resolved)
                    resolved[p.name] = val
                except (ValueError, NameError):
                    still_unresolved.append(p)
            if not still_unresolved:
                break
            if len(still_unresolved) == len(unresolved):
                # No progress — report warnings
                for p in still_unresolved:
                    self._circuit.warnings.append(
                        f"Line {p.line}: Cannot resolve .param {p.name} = {p.value_str}"
                    )
                break
            unresolved = still_unresolved

        self._circuit.params = resolved

    def _resolve_component_expressions(self) -> None:
        """Resolve {expression} values in components using resolved params."""
        for comp in self._circuit.components:
            if comp.value_expr is not None:
                try:
                    comp.value = comp.value_expr.resolve(self._circuit.params)
                except ValueError as e:
                    self._circuit.warnings.append(
                        f"Line {comp.line}: {e}"
                    )

    # ---- Node collection ----

    def _collect_nodes(self) -> None:
        """Gather the set of all unique node names from components."""
        nodes: set[str] = set()
        for comp in self._circuit.components:
            for n in comp.nodes:
                nodes.add(n)
        self._circuit.nodes = nodes
