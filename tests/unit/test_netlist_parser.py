"""Comprehensive tests for the SPICE netlist parser module.

Tests tokenizer, parser, validator, generator, and round-trip fidelity.
"""

import sys
import os
import math
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.netlist.tokenizer import Tokenizer, TokenType, parse_eng_value
from core.netlist.ast_nodes import ExpressionNode, ParamNode
from core.netlist.parser import NetlistParser, Circuit
from core.netlist.validator import NetlistValidator
from core.netlist.generator import NetlistGenerator
from core.netlist.directives import get_directive_spec, list_all_directives


# ---------------------------------------------------------------------------
# Test: Engineering suffix parsing
# ---------------------------------------------------------------------------

class TestEngineeringSuffixes:

    def test_femto(self):
        assert parse_eng_value("1f") == pytest.approx(1e-15)

    def test_pico(self):
        assert parse_eng_value("100p") == pytest.approx(100e-12)

    def test_nano(self):
        assert parse_eng_value("100n") == pytest.approx(100e-9)

    def test_micro(self):
        assert parse_eng_value("4.7u") == pytest.approx(4.7e-6)

    def test_milli(self):
        assert parse_eng_value("2.2m") == pytest.approx(2.2e-3)

    def test_kilo(self):
        assert parse_eng_value("1k") == pytest.approx(1e3)

    def test_mega(self):
        assert parse_eng_value("1Meg") == pytest.approx(1e6)

    def test_giga(self):
        assert parse_eng_value("2G") == pytest.approx(2e9)

    def test_tera(self):
        assert parse_eng_value("1T") == pytest.approx(1e12)

    def test_plain_number(self):
        assert parse_eng_value("3.14") == pytest.approx(3.14)

    def test_scientific_notation(self):
        assert parse_eng_value("1e-9") == pytest.approx(1e-9)

    def test_negative(self):
        assert parse_eng_value("-5k") == pytest.approx(-5000.0)


# ---------------------------------------------------------------------------
# Test: Tokenizer
# ---------------------------------------------------------------------------

class TestTokenizer:

    def test_component_line(self):
        tokens = Tokenizer("R1 in out 1k").tokenize()
        types = [t.type for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert types[0] == TokenType.COMPONENT_ID
        assert tokens[0].value == "R1"

    def test_dot_command(self):
        tokens = Tokenizer(".tran 0 5m 0 1u").tokenize()
        assert tokens[0].type == TokenType.DOT_COMMAND
        assert tokens[0].value == ".tran"

    def test_comment_stripping(self):
        tokens = Tokenizer("* This is a comment\nR1 a b 1k").tokenize()
        # Comment line should be gone; first real token is R1
        real = [t for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert real[0].value == "R1"

    def test_inline_comment(self):
        tokens = Tokenizer("R1 a b 1k ; inline comment").tokenize()
        values = [t.value for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert "inline" not in values
        assert "comment" not in values

    def test_continuation_line(self):
        text = "R1 a b\n+ 1k"
        tokens = Tokenizer(text).tokenize()
        # Should be merged into one logical line
        real = [t for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert len(real) == 4  # R1, a, b, 1k
        assert real[3].value == "1k"

    def test_curly_brace_expression(self):
        tokens = Tokenizer("R1 a b {R_val * 2}").tokenize()
        expr_tokens = [t for t in tokens if t.type == TokenType.EXPRESSION]
        assert len(expr_tokens) == 1
        assert expr_tokens[0].value == "R_val * 2"

    def test_quoted_string(self):
        tokens = Tokenizer('.include "models/diode.lib"').tokenize()
        str_tokens = [t for t in tokens if t.type == TokenType.STRING]
        assert len(str_tokens) == 1
        assert str_tokens[0].value == "models/diode.lib"

    def test_end_token(self):
        tokens = Tokenizer(".end").tokenize()
        assert tokens[0].type == TokenType.END


# ---------------------------------------------------------------------------
# Test: Parse simple RC circuit (the required example)
# ---------------------------------------------------------------------------

class TestParseSimpleRC:

    NETLIST = """\
* RC Low-Pass Filter
V1 in 0 SINE(0 5 1k)
R1 in out 1k
C1 out 0 100n
.tran 0 5m 0 1u
.end
"""

    def test_parse_title(self):
        circuit = NetlistParser().parse(self.NETLIST)
        assert "RC Low-Pass Filter" in circuit.title

    def test_component_count(self):
        circuit = NetlistParser().parse(self.NETLIST)
        assert len(circuit.components) == 3

    def test_resistor(self):
        circuit = NetlistParser().parse(self.NETLIST)
        r1 = circuit.get_component("R1")
        assert r1 is not None
        assert r1.prefix == "r"
        assert r1.nodes == ["in", "out"]
        assert r1.value == pytest.approx(1000.0)

    def test_capacitor(self):
        circuit = NetlistParser().parse(self.NETLIST)
        c1 = circuit.get_component("C1")
        assert c1 is not None
        assert c1.nodes == ["out", "0"]
        assert c1.value == pytest.approx(100e-9)

    def test_voltage_source(self):
        circuit = NetlistParser().parse(self.NETLIST)
        v1 = circuit.get_component("V1")
        assert v1 is not None
        assert v1.source_type == "SINE"
        assert v1.nodes == ["in", "0"]
        assert len(v1.source_params) == 3
        assert v1.source_params[0] == pytest.approx(0.0)
        assert v1.source_params[1] == pytest.approx(5.0)
        assert v1.source_params[2] == pytest.approx(1000.0)

    def test_tran_directive(self):
        circuit = NetlistParser().parse(self.NETLIST)
        tran = [d for d in circuit.directives if d.name == ".tran"]
        assert len(tran) == 1
        assert len(tran[0].args) == 4

    def test_nodes(self):
        circuit = NetlistParser().parse(self.NETLIST)
        assert "0" in circuit.nodes
        assert "in" in circuit.nodes
        assert "out" in circuit.nodes


# ---------------------------------------------------------------------------
# Test: All component types
# ---------------------------------------------------------------------------

class TestAllComponentTypes:

    def test_resistor(self):
        c = NetlistParser().parse("R1 1 0 10k\n.end")
        assert c.get_component("R1").value == pytest.approx(10000.0)

    def test_capacitor(self):
        c = NetlistParser().parse("C1 1 0 1u\n.end")
        assert c.get_component("C1").value == pytest.approx(1e-6)

    def test_inductor(self):
        c = NetlistParser().parse("L1 1 0 10m\n.end")
        assert c.get_component("L1").value == pytest.approx(0.01)

    def test_diode(self):
        c = NetlistParser().parse("D1 1 0 DMOD\n.model DMOD D (IS=1e-14)\n.end")
        d1 = c.get_component("D1")
        assert d1.model_name == "DMOD"
        assert d1.nodes == ["1", "0"]

    def test_bjt(self):
        c = NetlistParser().parse("Q1 c b e QNPN\n.model QNPN NPN (BF=100)\n.end")
        q1 = c.get_component("Q1")
        assert q1.prefix == "q"
        assert q1.nodes == ["c", "b", "e"]
        assert q1.model_name == "QNPN"

    def test_mosfet(self):
        c = NetlistParser().parse("M1 d g s b NMOD\n.model NMOD NMOS (VTO=0.7 KP=110u)\n.end")
        m1 = c.get_component("M1")
        assert m1.prefix == "m"
        assert len(m1.nodes) == 4
        assert m1.model_name == "NMOD"

    def test_voltage_source_dc(self):
        c = NetlistParser().parse("V1 1 0 5\n.end")
        v1 = c.get_component("V1")
        assert v1.source_type == "DC"
        assert v1.value == pytest.approx(5.0)

    def test_current_source(self):
        c = NetlistParser().parse("I1 1 0 1m\n.end")
        i1 = c.get_component("I1")
        assert i1.prefix == "i"
        assert i1.value == pytest.approx(1e-3)


# ---------------------------------------------------------------------------
# Test: Dot directives
# ---------------------------------------------------------------------------

class TestDirectives:

    def test_tran(self):
        c = NetlistParser().parse("V1 1 0 1\n.tran 1n 1u\n.end")
        d = [x for x in c.directives if x.name == ".tran"]
        assert len(d) == 1
        assert len(d[0].args) == 2

    def test_ac(self):
        c = NetlistParser().parse("V1 1 0 AC 1\n.ac DEC 10 1 1Meg\n.end")
        d = [x for x in c.directives if x.name == ".ac"]
        assert len(d) == 1
        assert d[0].args[0].upper() == "DEC"

    def test_dc(self):
        c = NetlistParser().parse("V1 1 0 1\n.dc V1 0 5 0.1\n.end")
        d = [x for x in c.directives if x.name == ".dc"]
        assert len(d) == 1

    def test_op(self):
        c = NetlistParser().parse("V1 1 0 1\n.op\n.end")
        d = [x for x in c.directives if x.name == ".op"]
        assert len(d) == 1

    def test_param(self):
        c = NetlistParser().parse(".param R_val=1k\nR1 1 0 {R_val}\n.end")
        assert "R_val" in c.params
        assert c.params["R_val"] == pytest.approx(1000.0)

    def test_options(self):
        c = NetlistParser().parse("V1 1 0 1\n.options RELTOL=1e-4 ABSTOL=1e-12\n.end")
        d = [x for x in c.directives if x.name == ".options"]
        assert len(d) == 1
        assert "RELTOL" in d[0].params


# ---------------------------------------------------------------------------
# Test: Comments and continuation
# ---------------------------------------------------------------------------

class TestCommentsAndContinuation:

    def test_star_comment_ignored(self):
        c = NetlistParser().parse("* comment\nR1 1 0 1k\n.end")
        assert len(c.components) == 1

    def test_semicolon_comment_ignored(self):
        c = NetlistParser().parse("; comment\nR1 1 0 1k\n.end")
        assert len(c.components) == 1

    def test_continuation_merges_lines(self):
        c = NetlistParser().parse("R1 1 0\n+ 1k\n.end")
        r1 = c.get_component("R1")
        assert r1.value == pytest.approx(1000.0)

    def test_inline_comment_stripped(self):
        c = NetlistParser().parse("R1 1 0 1k ; this is a comment\n.end")
        r1 = c.get_component("R1")
        assert r1.value == pytest.approx(1000.0)


# ---------------------------------------------------------------------------
# Test: .model and .subckt
# ---------------------------------------------------------------------------

class TestModelAndSubckt:

    def test_model_parsing(self):
        netlist = """\
D1 1 0 MYDIODE
.model MYDIODE D (IS=1e-14 N=1.05 BV=100)
.end
"""
        c = NetlistParser().parse(netlist)
        assert len(c.models) == 1
        model = c.models[0]
        assert model.name == "MYDIODE"
        assert model.model_type == "D"
        assert model.params["IS"] == pytest.approx(1e-14)
        assert model.params["N"] == pytest.approx(1.05)

    def test_subcircuit_parsing(self):
        netlist = """\
.subckt MYAMP in out vcc vss
R1 in mid 10k
R2 mid out 10k
.ends MYAMP
X1 a b vdd gnd MYAMP
.end
"""
        c = NetlistParser().parse(netlist)
        assert len(c.subcircuits) == 1
        subckt = c.subcircuits[0]
        assert subckt.name == "MYAMP"
        assert subckt.ports == ["in", "out", "vcc", "vss"]
        assert len(subckt.components) == 2


# ---------------------------------------------------------------------------
# Test: Validation
# ---------------------------------------------------------------------------

class TestValidation:

    def test_missing_ground(self):
        c = NetlistParser().parse("R1 a b 1k\n.end")
        result = NetlistValidator().validate(c)
        assert not result.valid
        assert any("ground" in e.lower() or "0" in e for e in result.errors)

    def test_floating_node(self):
        c = NetlistParser().parse("R1 1 0 1k\nR2 2 0 1k\n.end")
        result = NetlistValidator().validate(c)
        # Nodes 1 and 2 each only connect to one component
        assert any("floating" in w.lower() or "Floating" in w for w in result.warnings)

    def test_valid_circuit(self):
        netlist = """\
V1 in 0 5
R1 in out 1k
R2 out 0 1k
.end
"""
        c = NetlistParser().parse(netlist)
        result = NetlistValidator().validate(c)
        assert result.valid

    def test_duplicate_names(self):
        c = NetlistParser().parse("R1 1 0 1k\nR1 2 0 2k\n.end")
        result = NetlistValidator().validate(c)
        assert any("duplicate" in e.lower() or "Duplicate" in e for e in result.errors)


# ---------------------------------------------------------------------------
# Test: Round-trip (parse -> generate -> parse)
# ---------------------------------------------------------------------------

class TestRoundTrip:

    def test_simple_rc_round_trip(self):
        original = """\
* RC Low-Pass Filter
V1 in 0 SINE(0 5 1k)
R1 in out 1k
C1 out 0 100n
.tran 0 5m 0 1u
.end
"""
        parser = NetlistParser()
        gen = NetlistGenerator()

        circuit1 = parser.parse(original)
        generated = gen.generate(circuit1)
        circuit2 = NetlistParser().parse(generated)

        # Same number of components
        assert len(circuit2.components) == len(circuit1.components)

        # Same component names
        names1 = sorted(c.name for c in circuit1.components)
        names2 = sorted(c.name for c in circuit2.components)
        assert names1 == names2

        # Same node sets
        assert circuit1.nodes == circuit2.nodes

        # Same resistor value
        r1_orig = circuit1.get_component("R1")
        r1_rt = circuit2.get_component("R1")
        assert r1_orig.value == pytest.approx(r1_rt.value)

        # Same capacitor value
        c1_orig = circuit1.get_component("C1")
        c1_rt = circuit2.get_component("C1")
        assert c1_orig.value == pytest.approx(c1_rt.value)

        # Same directive count
        assert len(circuit2.directives) == len(circuit1.directives)


# ---------------------------------------------------------------------------
# Test: .param and {expression} resolution
# ---------------------------------------------------------------------------

class TestParamAndExpression:

    def test_simple_param_resolution(self):
        netlist = """\
.param R_val=1k
R1 1 0 {R_val}
.end
"""
        c = NetlistParser().parse(netlist)
        r1 = c.get_component("R1")
        assert r1.value == pytest.approx(1000.0)

    def test_expression_with_math(self):
        netlist = """\
.param R_base=1k
.param R_val=R_base*2
R1 1 0 {R_val}
.end
"""
        c = NetlistParser().parse(netlist)
        r1 = c.get_component("R1")
        assert r1.value == pytest.approx(2000.0)

    def test_expression_node_resolve(self):
        expr = ExpressionNode(expression="x * 2 + 1")
        result = expr.resolve({"x": 5.0})
        assert result == pytest.approx(11.0)

    def test_expression_with_functions(self):
        expr = ExpressionNode(expression="sqrt(4) + pi")
        result = expr.resolve({})
        assert result == pytest.approx(2.0 + math.pi)


# ---------------------------------------------------------------------------
# Test: Directives registry
# ---------------------------------------------------------------------------

class TestDirectivesRegistry:

    def test_known_directives_count(self):
        all_dirs = list_all_directives()
        assert len(all_dirs) >= 25

    def test_tran_spec(self):
        spec = get_directive_spec(".tran")
        assert spec is not None
        assert spec.min_args == 1

    def test_unknown_directive(self):
        spec = get_directive_spec(".nonexistent")
        assert spec is None
