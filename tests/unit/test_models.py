"""Tests for all device models."""

import numpy as np
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.models.resistor import Resistor
from core.models.capacitor import Capacitor
from core.models.inductor import Inductor
from core.models.diode import Diode
from core.models.bjt import BJT
from core.models.mosfet import MOSFET
from core.models.voltage_source import VoltageSource, CurrentSource
from core.models.behavioral_source import BehavioralSource
from core.models.subcircuit import SubcircuitDefinition, OpAmpSubcircuit


class TestResistor:
    def test_basic_resistance(self):
        r = Resistor("R1", [1, 0], 1000.0)
        assert r.resistance == 1000.0
        assert r.conductance == pytest.approx(0.001)

    def test_temperature_dependence(self):
        r = Resistor("R1", [1, 0], 1000.0, {"TC1": 0.004, "TC2": 0.0, "TNOM": 27.0})
        r.set_temperature(27.0)
        assert r.resistance == pytest.approx(1000.0)
        r.set_temperature(127.0)
        # R(127) = 1000 * (1 + 0.004*100) = 1400
        assert r.resistance == pytest.approx(1400.0)

    def test_evaluate(self):
        r = Resistor("R1", [1, 0], 1000.0)
        result = r.evaluate({1: 5.0, 0: 0.0})
        assert result["current"] == pytest.approx(0.005)
        assert result["power"] == pytest.approx(0.025)


class TestCapacitor:
    def test_creation(self):
        c = Capacitor("C1", [1, 0], 100e-9)
        assert c.value == 100e-9

    def test_evaluate(self):
        c = Capacitor("C1", [1, 0], 1e-6)
        result = c.evaluate({1: 5.0, 0: 0.0})
        assert result["voltage"] == pytest.approx(5.0)
        assert result["charge"] == pytest.approx(5e-6)


class TestInductor:
    def test_creation(self):
        l = Inductor("L1", [1, 0], 10e-3)
        assert l.value == 10e-3


class TestDiode:
    def test_forward_bias(self):
        d = Diode("D1", [1, 0], params={"IS": 1e-14, "N": 1.0})
        result = d.evaluate({1: 0.7, 0: 0.0})
        # At 0.7V forward bias, current should be significant
        assert result["current"] > 0.001  # > 1mA

    def test_reverse_bias(self):
        d = Diode("D1", [1, 0], params={"IS": 1e-14, "N": 1.0})
        result = d.evaluate({1: -1.0, 0: 0.0})
        # Reverse bias: current ≈ -Is
        assert abs(result["current"]) < 1e-10

    def test_iv_curve_shape(self):
        """Verify exponential I-V characteristic."""
        d = Diode("D1", [1, 0], params={"IS": 1e-14, "N": 1.0})
        currents = []
        for v in np.arange(0.5, 0.8, 0.05):
            result = d.evaluate({1: v, 0: 0.0})
            currents.append(result["current"])
        # Each step should increase current by roughly exp(0.05/0.026) ≈ 6.8x
        for i in range(1, len(currents)):
            if currents[i-1] > 1e-10:
                ratio = currents[i] / currents[i-1]
                assert ratio > 3  # Should be ~6.8 but allow margin

    def test_conductance_positive(self):
        d = Diode("D1", [1, 0])
        gd = d._diode_conductance(0.6)
        assert gd > 0

    def test_1n4148_parameters(self):
        """Test with 1N4148 parameters."""
        d = Diode("D1", [1, 0], params={"IS": 2.52e-9, "N": 1.752, "RS": 0.568})
        result = d.evaluate({1: 0.6, 0: 0.0})
        assert result["current"] > 0  # Should conduct at 0.6V


class TestBJT:
    def test_npn_active(self):
        """NPN BJT in active mode: Vbe=0.7V, Vbc=-4V."""
        bjt = BJT("Q1", [2, 1, 0], params={"IS": 1e-14, "BF": 100, "BR": 1.0})
        Ic, Ib, Ie = bjt.compute_currents(0.7, -4.0)
        # Active: Ic ≈ Is*exp(Vbe/Vt), Ib ≈ Ic/Bf
        assert Ic > 0
        assert Ib > 0
        assert abs(Ic / Ib - 100) < 20  # Beta ≈ 100

    def test_npn_cutoff(self):
        """NPN in cutoff: Vbe=0, Vbc=0."""
        bjt = BJT("Q1", [2, 1, 0], params={"IS": 1e-14, "BF": 100})
        Ic, Ib, Ie = bjt.compute_currents(0.0, 0.0)
        assert abs(Ic) < 1e-10
        assert abs(Ib) < 1e-10

    def test_pnp(self):
        """PNP BJT should have reversed current signs."""
        bjt = BJT("Q1", [2, 1, 0], polarity="PNP", params={"IS": 1e-14, "BF": 100})
        Ic, Ib, Ie = bjt.compute_currents(-0.7, 4.0)
        assert Ic < 0  # Current flows opposite

    def test_evaluate(self):
        bjt = BJT("Q1", [2, 1, 0], params={"IS": 1e-14, "BF": 100})
        result = bjt.evaluate({2: 5.0, 1: 0.7, 0: 0.0})
        assert "Ic" in result
        assert "Ib" in result
        assert "Vbe" in result


class TestMOSFET:
    def test_cutoff(self):
        """MOSFET in cutoff: Vgs < Vth."""
        m = MOSFET("M1", [2, 1, 0], params={"VTO": 1.0, "KP": 2e-5, "W": 10e-6, "L": 1e-6})
        Id = m.compute_current(0.5, 5.0)
        assert abs(Id) < 1e-10  # Should be ~0 (only gmin leakage)

    def test_saturation(self):
        """MOSFET in saturation: Vgs-Vth < Vds."""
        m = MOSFET("M1", [2, 1, 0], params={"VTO": 1.0, "KP": 2e-5, "W": 10e-6, "L": 1e-6, "LAMBDA": 0.0})
        Id = m.compute_current(3.0, 5.0)
        # Id = Kp/2 * W/L * (Vgs-Vth)^2 = 2e-5/2 * 10 * (2)^2 = 4e-4 A
        expected = 2e-5 / 2 * 10 * 4  # = 4e-4
        assert Id == pytest.approx(expected, rel=0.01)

    def test_linear(self):
        """MOSFET in linear: Vds < Vgs-Vth."""
        m = MOSFET("M1", [2, 1, 0], params={"VTO": 1.0, "KP": 2e-5, "W": 10e-6, "L": 1e-6, "LAMBDA": 0.0})
        Id = m.compute_current(3.0, 0.5)
        # Linear: Id = Kp*W/L*((Vgs-Vth)*Vds - Vds^2/2) = 2e-5*10*(2*0.5 - 0.125) = 1.875e-4
        expected = 2e-5 * 10 * (2 * 0.5 - 0.5**2 / 2)
        assert Id == pytest.approx(expected, rel=0.01)

    def test_regions(self):
        m = MOSFET("M1", [2, 1, 0], params={"VTO": 1.0, "KP": 2e-5})
        result = m.evaluate({2: 5.0, 1: 3.0, 0: 0.0})
        assert result["region"] == "saturation"
        result2 = m.evaluate({2: 0.5, 1: 3.0, 0: 0.0})
        assert result2["region"] == "linear"
        result3 = m.evaluate({2: 5.0, 1: 0.5, 0: 0.0})
        assert result3["region"] == "cutoff"


class TestVoltageSource:
    def test_dc(self):
        v = VoltageSource("V1", [1, 0], 5.0)
        assert v.voltage_at(0) == 5.0
        assert v.voltage_at(1.0) == 5.0

    def test_sine(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="SINE",
                          source_params={"Voff": 0, "Vamp": 5, "Freq": 1000})
        # At t=0.25ms, sin(2*pi*1000*0.00025) = sin(pi/2) = 1 → V = 5
        assert v.voltage_at(0.25e-3) == pytest.approx(5.0, abs=0.01)

    def test_pulse(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="PULSE",
                          source_params={"V1": 0, "V2": 5, "Td": 0, "Tr": 1e-9, "Tf": 1e-9,
                                          "Ton": 0.5e-3, "Tper": 1e-3})
        assert v.voltage_at(0.1e-3) == pytest.approx(5.0, abs=0.1)  # During on time
        assert v.voltage_at(0.8e-3) == pytest.approx(0.0, abs=0.1)  # During off time

    def test_pwl(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="PWL",
                          source_params={"points": [(0, 0), (1e-3, 5), (2e-3, 0)]})
        assert v.voltage_at(0.5e-3) == pytest.approx(2.5)
        assert v.voltage_at(1e-3) == pytest.approx(5.0)

    def test_chirp(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="CHIRP",
                          source_params={"Vamp": 1, "Fstart": 100, "Fstop": 10000, "T": 1e-3})
        val = v.voltage_at(0.5e-3)
        assert -1.0 <= val <= 1.0

    def test_exp(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="EXP",
                          source_params={"V1": 0, "V2": 5, "Td1": 0, "Tau1": 1e-3,
                                          "Td2": 100, "Tau2": 1e-3})  # Td2 far away
        assert v.voltage_at(0) == pytest.approx(0.0)
        # After ~5 time constants (before Td2), should be near V2
        assert v.voltage_at(10e-3) == pytest.approx(5.0, abs=0.1)

    def test_sffm(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="SFFM",
                          source_params={"Voff": 0, "Vamp": 1, "Fc": 1000, "MDI": 1, "Fs": 100})
        val = v.voltage_at(1e-3)
        assert -2.0 <= val <= 2.0

    def test_breakpoints_pulse(self):
        v = VoltageSource("V1", [1, 0], 0.0, source_type="PULSE",
                          source_params={"V1": 0, "V2": 5, "Td": 0, "Tr": 10e-6,
                                          "Tf": 10e-6, "Ton": 0.5e-3, "Tper": 1e-3})
        bp = v.get_breakpoints(0, 2e-3)
        assert len(bp) > 0


class TestBehavioralSource:
    def test_simple_expression(self):
        b = BehavioralSource("B1", [1, 0], expression="3.0 + 2.0")
        result = b.evaluate_expression({"time": 0})
        assert result == pytest.approx(5.0)

    def test_table_lookup(self):
        b = BehavioralSource("B1", [1, 0],
                             expression="table(V(1), 0,0, 1,5, 2,10)")
        result = b.evaluate_expression({"V(1)": 0.5, "time": 0})
        assert result == pytest.approx(2.5)

    def test_math_functions(self):
        b = BehavioralSource("B1", [1, 0], expression="sin(pi/2)")
        result = b.evaluate_expression({"time": 0})
        assert result == pytest.approx(1.0)


class TestSubcircuit:
    def test_opamp_creation(self):
        opamp = OpAmpSubcircuit("LM741", gain=200000, gbw=1e6)
        assert opamp.params["GAIN"] == 200000
        assert opamp.pins == ["INP", "INM", "OUT"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
