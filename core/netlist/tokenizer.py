"""SPICE Netlist Lexical Scanner.

Tokenizes SPICE netlist text into a stream of typed tokens, handling:
- Component instance lines (R, C, L, D, Q, M, V, I, etc.)
- Engineering suffixes (f, p, n, u, m, k, Meg, G, T)
- Dot commands (.tran, .ac, .dc, .param, .model, .subckt, etc.)
- Comments (* or ; prefixed, and inline ; comments)
- Continuation lines (+ at start of line)
- Quoted strings and curly-brace expressions

Reference: CircuitForge Pro SRD - Netlist Module
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Iterator


class TokenType(Enum):
    """All token types produced by the scanner."""
    COMPONENT_ID = auto()      # R1, C2, V1, Mfet1 ...
    NODE_NAME = auto()         # in, out, 0, net1 ...
    NUMBER = auto()            # 1000, 3.14, 1e-9 ...
    ENG_VALUE = auto()         # 1k, 100n, 4.7u ...
    DOT_COMMAND = auto()       # .tran, .ac, .param ...
    EQUALS = auto()            # =
    LPAREN = auto()            # (
    RPAREN = auto()            # )
    COMMA = auto()             # ,
    STRING = auto()            # "quoted string"
    EXPRESSION = auto()        # {expression}
    IDENTIFIER = auto()        # generic word
    NEWLINE = auto()           # logical line boundary
    COMMENT = auto()           # comment text (usually discarded)
    END = auto()               # .end directive
    PLUS = auto()              # + continuation marker
    SEMICOLON = auto()         # ;
    EOF = auto()


@dataclass
class Token:
    """A single token with type, value, and source location."""
    type: TokenType
    value: str
    line: int = 0
    col: int = 0

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, L{self.line})"


# ---- Engineering suffix map ----

ENGINEERING_SUFFIXES: dict[str, float] = {
    "f":   1e-15,
    "p":   1e-12,
    "n":   1e-9,
    "u":   1e-6,
    "m":   1e-3,
    "k":   1e3,
    "meg": 1e6,
    "g":   1e9,
    "t":   1e12,
}

# Regex to match a number with optional engineering suffix.
# Captures: (number_part)(suffix_part)
_ENG_VALUE_RE = re.compile(
    r'^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)'   # numeric part
    r'(meg|[fpnumkgtFPNUMKGT])?'                       # optional suffix
    r'(\S*)',                                            # trailing chars (e.g. units like "Hz", "Ohm")
    re.IGNORECASE,
)

# Component prefix letters (first char determines component type)
_COMPONENT_PREFIXES = set("RCLDQMJVIEFGHBKSTrcldjqmjviefghbkst")

# Dot commands recognized by the scanner
_DOT_COMMANDS = {
    ".tran", ".ac", ".dc", ".op", ".param", ".step", ".meas",
    ".options", ".model", ".subckt", ".ends", ".lib", ".include",
    ".end", ".print", ".plot", ".four", ".noise", ".sens",
    ".tf", ".temp", ".global", ".nodeset", ".ic", ".save",
    ".func", ".control", ".endc",
}


def parse_eng_value(text: str) -> float:
    """Parse a numeric string with optional engineering suffix to float.

    Examples:
        '1k'    -> 1000.0
        '100n'  -> 1e-7
        '4.7u'  -> 4.7e-6
        '3.3'   -> 3.3
        '1Meg'  -> 1e6
        '1e-3'  -> 0.001
    """
    text = text.strip()
    m = _ENG_VALUE_RE.match(text)
    if not m:
        raise ValueError(f"Cannot parse engineering value: {text!r}")
    num_str, suffix, _ = m.groups()
    value = float(num_str)
    if suffix:
        multiplier = ENGINEERING_SUFFIXES.get(suffix.lower())
        if multiplier is None:
            raise ValueError(f"Unknown engineering suffix: {suffix!r}")
        value *= multiplier
    return value


def is_number(text: str) -> bool:
    """Check if text looks like a number (with optional eng suffix)."""
    try:
        parse_eng_value(text)
        return True
    except (ValueError, TypeError):
        return False


class Tokenizer:
    """Lexical scanner for SPICE netlists.

    Usage:
        tokenizer = Tokenizer(netlist_text)
        tokens = tokenizer.tokenize()
    """

    def __init__(self, text: str):
        self._raw = text
        self._lines: list[str] = []
        self._tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        """Tokenize the entire netlist and return a list of tokens."""
        self._preprocess()
        self._scan()
        return self._tokens

    # ---- Pre-processing ----

    def _preprocess(self) -> None:
        """Handle continuation lines and strip comments.

        Continuation lines (starting with +) are merged with the previous
        logical line.  Comments (* or ; prefix) are discarded.  Inline
        comments (after ;) are stripped.
        """
        raw_lines = self._raw.replace("\r\n", "\n").split("\n")
        logical_lines: list[tuple[int, str]] = []  # (original_line_no, text)

        for i, line in enumerate(raw_lines, start=1):
            stripped = line.strip()

            # Skip blank lines
            if not stripped:
                continue

            # Full-line comments
            if stripped.startswith("*") or stripped.startswith(";"):
                continue

            # Strip inline comments (but not inside quotes or braces)
            cleaned = self._strip_inline_comment(stripped)

            # Continuation line
            if cleaned.startswith("+"):
                cleaned = cleaned[1:].strip()
                if logical_lines:
                    prev_lineno, prev_text = logical_lines[-1]
                    logical_lines[-1] = (prev_lineno, prev_text + " " + cleaned)
                else:
                    logical_lines.append((i, cleaned))
            else:
                logical_lines.append((i, cleaned))

        self._lines = logical_lines

    @staticmethod
    def _strip_inline_comment(line: str) -> str:
        """Remove inline comment (;) respecting quotes and braces."""
        in_quotes = False
        brace_depth = 0
        for i, ch in enumerate(line):
            if ch == '"':
                in_quotes = not in_quotes
            elif ch == '{' and not in_quotes:
                brace_depth += 1
            elif ch == '}' and not in_quotes:
                brace_depth = max(0, brace_depth - 1)
            elif ch == ';' and not in_quotes and brace_depth == 0:
                return line[:i].rstrip()
        return line

    # ---- Scanning ----

    def _scan(self) -> None:
        """Convert pre-processed logical lines into tokens."""
        for lineno, line in self._lines:
            self._scan_line(lineno, line)
            self._tokens.append(Token(TokenType.NEWLINE, "\\n", lineno))
        self._tokens.append(Token(TokenType.EOF, "", 0))

    def _scan_line(self, lineno: int, line: str) -> None:
        """Tokenize a single logical line."""
        pos = 0
        length = len(line)
        first_token = True

        while pos < length:
            # Skip whitespace
            if line[pos] in (' ', '\t'):
                pos += 1
                continue

            # Quoted string
            if line[pos] == '"':
                end = line.index('"', pos + 1) if '"' in line[pos + 1:] else length
                if end == length:
                    val = line[pos + 1:]
                    pos = length
                else:
                    end = line.index('"', pos + 1)
                    val = line[pos + 1:end]
                    pos = end + 1
                self._tokens.append(Token(TokenType.STRING, val, lineno, pos))
                first_token = False
                continue

            # Curly-brace expression
            if line[pos] == '{':
                depth = 1
                start = pos + 1
                pos += 1
                while pos < length and depth > 0:
                    if line[pos] == '{':
                        depth += 1
                    elif line[pos] == '}':
                        depth -= 1
                    pos += 1
                expr = line[start:pos - 1]
                self._tokens.append(Token(TokenType.EXPRESSION, expr, lineno, start))
                first_token = False
                continue

            # Single-character tokens
            if line[pos] == '=':
                self._tokens.append(Token(TokenType.EQUALS, "=", lineno, pos))
                pos += 1
                first_token = False
                continue
            if line[pos] == '(':
                self._tokens.append(Token(TokenType.LPAREN, "(", lineno, pos))
                pos += 1
                first_token = False
                continue
            if line[pos] == ')':
                self._tokens.append(Token(TokenType.RPAREN, ")", lineno, pos))
                pos += 1
                first_token = False
                continue
            if line[pos] == ',':
                self._tokens.append(Token(TokenType.COMMA, ",", lineno, pos))
                pos += 1
                first_token = False
                continue

            # Word / number / identifier
            start = pos
            while pos < length and line[pos] not in (' ', '\t', '=', '(', ')', ',', '{', '}', '"'):
                pos += 1
            word = line[start:pos]

            if not word:
                pos += 1
                continue

            token = self._classify_word(word, lineno, start, first_token)
            self._tokens.append(token)
            first_token = False

    def _classify_word(self, word: str, lineno: int, col: int, first_on_line: bool) -> Token:
        """Determine the token type of a scanned word."""
        lower = word.lower()

        # Dot command
        if word.startswith("."):
            if lower == ".end":
                return Token(TokenType.END, word, lineno, col)
            if lower in _DOT_COMMANDS:
                return Token(TokenType.DOT_COMMAND, word, lineno, col)
            # Unknown dot command — still treat as dot command
            return Token(TokenType.DOT_COMMAND, word, lineno, col)

        # Component identifier (first token on line, starts with component letter)
        if first_on_line and word[0] in _COMPONENT_PREFIXES:
            return Token(TokenType.COMPONENT_ID, word, lineno, col)

        # Number with engineering suffix
        if _ENG_VALUE_RE.match(word):
            try:
                parse_eng_value(word)
                return Token(TokenType.ENG_VALUE, word, lineno, col)
            except ValueError:
                pass

        # Plain number
        try:
            float(word)
            return Token(TokenType.NUMBER, word, lineno, col)
        except ValueError:
            pass

        # Node name or generic identifier
        return Token(TokenType.NODE_NAME, word, lineno, col)
