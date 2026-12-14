"""Small regression checks for GrowAcq's instance description and MiniZinc translation."""

import enum

import pandas as pd
import pytest

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.adapter import Collection, Domain, MznVar


def test_to_minizinc_converts_equality_and_shifts_indices():
    assert Adapter._to_minizinc("(x[0,1]) != (x[2,3])", {}) == "constraint x[1, 2] != x[3, 4];\n"
    assert Adapter._to_minizinc("(x[0]) == (y[1])", {}) == "constraint x[1] = y[2];\n"


def test_to_minizinc_skips_blank_lines():
    assert Adapter._to_minizinc("x[0] <= 1\n\ny[0] >= 2\n", {}) == \
        "constraint x[1] <= 1;\nconstraint y[1] >= 2;\n"


def test_to_minizinc_translates_set_refs():
    # A scalar set indicator becomes a membership test in the set; the bare variable keeps its parentheses
    assert Adapter._to_minizinc("(hosts[1]) <= (w)", {"hosts": [1, 2, 3]}) == \
        "constraint bool2int(2 in hosts) <= (w);\n"
    # An array-of-sets indicator keeps its element index, which the index shift makes 1-based
    assert Adapter._to_minizinc("(shifts[1,2]) != (x[0])", {"shifts": [0, 1, 2]}) == \
        "constraint bool2int(2 in shifts[2]) != x[1];\n"
    # Two set indicators in one constraint
    assert Adapter._to_minizinc("(shifts[0,3]) != (shifts[1,0])", {"shifts": [0, 1, 2, 3]}) == \
        "constraint bool2int(3 in shifts[1]) != bool2int(0 in shifts[2]);\n"
    # The langDist distance template over an enum set indicator; the inner (x[1]) loses its parentheses
    assert Adapter._to_minizinc("(abs((DEPT[0]) + (-(w)))) == (abs((x[0]) + (-(x[1]))))",
                                {"DEPT": ["A", "B"]}) == \
        "constraint (abs(bool2int(A in DEPT) + (-(w)))) = (abs(x[1] + (-x[2])));\n"


def test_scalar_description_int_float_and_array():
    train = pd.DataFrame({"instance_obj": [{}]})
    scalar = MznVar("n", Domain.int, [], [], 3, 3, False, None)
    assert Adapter._scalar_description(scalar, train) == \
        {"name": "n", "domain": "int", "min": 3, "max": 3, "shape": None}
    array = MznVar("x", Domain.int, [Collection.array], [{1, 2, 3}], 0, 5, True, None)
    assert Adapter._scalar_description(array, train) == \
        {"name": "x", "domain": "int", "min": 0, "max": 5, "shape": (3,)}
    float_var = MznVar("w", Domain.float, [], [], 1.4, 2.6, True, None)
    assert Adapter._scalar_description(float_var, train) == \
        {"name": "w", "domain": "int", "min": 1, "max": 3, "shape": None}


def test_scalar_description_enum_and_bool():
    train = pd.DataFrame({"instance_obj": [{}]})
    dept = enum.Enum("DEPT", ["A", "B", "C"])
    enum_var = MznVar("d", Domain.enum, [], [], None, None, True, dept)
    assert Adapter._scalar_description(enum_var, train) == \
        {"name": "d", "domain": "int", "min": 1, "max": 3, "shape": None}
    bool_var = MznVar("b", Domain.bool, [], [], None, None, True, None)
    assert Adapter._scalar_description(bool_var, train) == {"name": "b", "domain": "bool", "shape": None}


def test_scalar_description_pins_array_params():
    train = pd.DataFrame({"instance_obj": [{"x": [1, 2, 3], "w": [0.4, 1.6], "m": [[1, 2, 3], [4, 5, 0]]}]})
    int_param = MznVar("x", Domain.int, [Collection.array], [{1, 2, 3}], 0, 5, False, None)
    assert Adapter._scalar_description(int_param, train) == \
        {"name": "x", "domain": "int", "min": 0, "max": 5, "shape": (3,), "fixed": True, "values": [1, 2, 3]}
    float_param = MznVar("w", Domain.float, [Collection.array], [{1, 2}], 0.4, 1.6, False, None)
    assert Adapter._scalar_description(float_param, train) == \
        {"name": "w", "domain": "int", "min": 0, "max": 2, "shape": (2,), "fixed": True, "values": [0, 2]}
    mat_param = MznVar("m", Domain.int, [Collection.array], [{1, 2}, {1, 2, 3}], 0, 5, False, None)
    assert Adapter._scalar_description(mat_param, train) == \
        {"name": "m", "domain": "int", "min": 0, "max": 5, "shape": (2, 3), "fixed": True,
         "values": [[1, 2, 3], [4, 5, 0]]}
    # Scalars are already fixed by their bounds and variables stay free, so neither is pinned
    scalar = MznVar("n", Domain.int, [], [], 3, 3, False, None)
    var_array = MznVar("y", Domain.int, [Collection.array], [{1, 2}], 0, 1, True, None)
    assert "fixed" not in Adapter._scalar_description(scalar, train)
    assert "fixed" not in Adapter._scalar_description(var_array, train)


def test_set_description_var_and_param():
    # An int set variable is generalized to every integer within its bounds, not just the observed members
    var_set = MznVar("hosts", Domain.int, [Collection.set], [{1, 2, 3, 8}], 1, 8, True, None)
    assert Adapter._set_description(var_set, pd.DataFrame({"instance_obj": [{}]})) == {
        "name": "hosts", "domain": "bool", "fixed": False, "shape": [8]
    }
    param_set = MznVar("Grains", Domain.int, [Collection.set], [{1, 2}], None, None, False, None)
    train = pd.DataFrame({"instance_obj": [{"Grains": {1, 2}}]})
    assert Adapter._set_description(param_set, train) == {
        "name": "Grains", "domain": "bool", "fixed": True, "shape": [2], "values": [1, 1]
    }


def test_set_description_pins_enum_set_param():
    dept = enum.Enum("DEPT", ["A", "B", "C"])
    enum_set = MznVar("DEPT", Domain.enum, [Collection.set], [{dept.A, dept.B, dept.C}], None, None, False, dept)
    train = pd.DataFrame({"instance_obj": [{"DEPT": {dept.A, dept.B}}]})
    desc = Adapter._set_description(enum_set, train)
    assert desc["fixed"] is True
    assert desc["values"] == [1, 1, 0]


def test_set_description_rejects_3d_sets():
    # A set of more than two dimensions (an array of arrays of sets) has no indicator representation
    s3 = MznVar("s3", Domain.int, [Collection.array, Collection.array, Collection.set],
                [{1, 2}, {1, 3}, {1, 3}], None, None, False, None)
    with pytest.raises(ValueError, match="more than two dimensions"):
        Adapter._set_description(s3, pd.DataFrame({"instance_obj": [{}]}))


def test_instance_values_rejects_disagreeing_rows():
    # The parameter is described once for the whole instance, so all rows must hold the same value
    train = pd.DataFrame({"instance_obj": [{"x": [1, 2, 3]}, {"x": [1, 2, 4]}]})
    array = MznVar("x", Domain.int, [Collection.array], [{1, 2, 3}], 0, 5, False, None)
    with pytest.raises(ValueError, match="disagree"):
        Adapter._scalar_description(array, train)


def test_translate_output_includes_declarations_and_raw_comments():
    adapter = Adapter.__new__(Adapter)
    symbols = {"x": MznVar("x", Domain.int, [], [], 0, 1, True, None)}
    model = adapter._translate_output(symbols, "x[0] != 1", "")
    assert "var 0..1: x;" in model
    assert "constraint x[1] != 1;" in model
    assert "% x[0] != 1" in model


def test_translate_output_prepends_stderr_as_comments():
    adapter = Adapter.__new__(Adapter)
    symbols = {"x": MznVar("x", Domain.int, [], [], 0, 1, True, None)}
    model = adapter._translate_output(symbols, "x[0] != 1", "warning: deprecated\nsecond line\n")
    assert model.startswith("% warning: deprecated\n% second line\n\n% The model learned by GrowAcq")
    # An empty stderr leaves the model unchanged
    assert adapter._translate_output(symbols, "x[0] != 1", "").startswith("\n% The model learned")


def test_translate_output_refers_to_enum_members_by_name():
    adapter = Adapter.__new__(Adapter)
    dept = enum.Enum("DEPT", ["A", "B", "C"])
    symbols = {
        "DEPT": MznVar("DEPT", Domain.enum, [Collection.set], [{dept.A, dept.B, dept.C}], None, None, False, dept),
        "w": MznVar("w", Domain.int, [], [], 0, 1, True, None),
    }
    model = adapter._translate_output(symbols, "(DEPT[0]) == (w)", "")
    assert "enum DEPT;" in model
    assert "constraint bool2int(A in DEPT) = (w);" in model


def test_instance_description_mixed_symbols():
    adapter = Adapter.__new__(Adapter)
    symbols = {
        "n": MznVar("n", Domain.int, [], [], 3, 3, False, None),
        "hosts": MznVar("hosts", Domain.int, [Collection.set], [{1, 2, 3}], 1, 3, True, None),
        "x": MznVar("x", Domain.int, [Collection.array], [{1, 2}], 0, 1, True, None),
    }
    train = pd.DataFrame({"instance_obj": [{}]})
    assert adapter._instance_description(symbols, train) == {"variables": [
        {"name": "n", "domain": "int", "min": 3, "max": 3, "shape": None},
        {"name": "hosts", "domain": "bool", "fixed": False, "shape": [3]},
        {"name": "x", "domain": "int", "min": 0, "max": 1, "shape": (2,)},
    ]}