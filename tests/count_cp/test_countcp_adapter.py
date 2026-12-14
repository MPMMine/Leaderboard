"""
Regression tests for COUNT-CP input, the learner script and MiniZinc translation.

This file includes AI-generated tests. The Docker and learner calls are
simulated here. Use run_benchmark.py to exercise the real Docker image.
"""

import importlib.util
import json
import logging
import runpy
import sys
from datetime import timedelta
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import minizinc
import pandas as pd
import pytest

from mpmmine.evaluator.adapter import AdapterException, Collection, Domain, MznVar
from mpmmine.evaluator.evaluator import Evaluator

adapter_path = Path(__file__).resolve().parents[2] / "algorithms" / "COUNT-CP" / "adapter.py"
spec = importlib.util.spec_from_file_location("countcp_adapter", adapter_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Adapter = module.Adapter

City = Enum("City", ["Bristol", "Brighton", "London"])
Partial = Enum("Partial", ["Bristol", "London"])


def symbol(name, collection=(), indices=(), var=True, enum_type=City):
    return MznVar(name, Domain.enum, list(collection), list(indices), None, None, var, enum_type)


def symbols_with(**variables):
    return {"CITY": symbol("CITY", [Collection.set], [set(City)], False), **variables}


def prepare(symbols, examples, parameters=None):
    if parameters is None:
        parameters = {"CITY": set(City)}
    train = pd.DataFrame([
        {"instance_obj": parameters, "example_obj": example, "actual_class": True}
        for example in examples
    ])
    adapter = Adapter.__new__(Adapter)
    result = adapter.prepare_training_data(train, symbols, 1)
    return json.loads(json.dumps(result))


@pytest.mark.parametrize(("examples", "message"), [
    ([{"x": [[1, 2], [3, 4]]}, {"y": [[1, 2], [3, 4]]}], "different (parameters|variables)"),
    ([{"x": [[1, 2], [3]]}], "irregular array for x"),
    ([{"x": [[1, 2], [3, 4]]}, {"x": [[1, 2, 3], [4, 5, 6]]}], "expected shape"),
])
def test_prepare_rejects_inconsistent_training_examples(examples, message):
    """Reject mismatched variable names, uneven rows and changes in array shape between examples."""
    symbols = {"x": MznVar("x", Domain.int, [Collection.array, Collection.array],
                          [{1, 2}, {1, 2}], 1, 6, True, None)}
    with pytest.raises(AdapterException, match=message):
        prepare(symbols, examples, parameters={})


def test_prepare_rejects_3d_decision_variables():
    """Check that the adapter rejects a 3D array before passing it to the learner."""
    symbols = {"x": MznVar("x", Domain.int, [Collection.array] * 3,
                          [{1, 2}] * 3, 1, 8, True, None)}
    example = {"x": [[[1, 2], [3, 4]], [[5, 6], [7, 8]]]}
    with pytest.raises(AdapterException, match="x, with 3 dimensions"):
        prepare(symbols, [example], parameters={})


def test_prepare_rejects_float_decisions_even_when_training_values_are_integral():
    """A training value of 3.0 still belongs to a floating-point decision variable."""
    symbols = {"x": MznVar("x", Domain.float, [], [], 3.0, 3.0, True, None)}
    with pytest.raises(AdapterException, match="floating point decision variables"):
        prepare(symbols, [{"x": 3.0}], parameters={})


def test_numeric_set_bits_and_references_use_the_same_interval():
    """The middle bit represents 5 even if training only contains 4 and 6."""
    hosts = MznVar("hosts", Domain.int, [Collection.set], [{4, 6}], 4, 6, True, None)
    symbols = {"hosts": hosts}
    data = prepare(symbols, [{"hosts": {4, 6}}, {"hosts": {6}}], parameters={})
    assert data["solutions"] == [{"hosts": [1, 0, 1]}, {"hosts": [0, 0, 1]}]
    assert data["formatTemplate"]["hosts"] == [{"low": 0, "high": 1}] * 3
    adapter = Adapter.__new__(Adapter)
    assert adapter.translate_single_var("hosts-1", symbols) == "bool2int(5 in hosts)"


def test_prepare_accepts_consistent_matrices():
    """Keep the shape of both matrices and use the same training bounds for every entry."""
    symbols = {"x": MznVar("x", Domain.int, [Collection.array, Collection.array],
                          [{1, 2}, {1, 2}], 1, 8, True, None)}
    examples = [{"x": [[1, 2], [3, 4]]}, {"x": [[5, 6], [7, 8]]}]
    data = prepare(symbols, examples, parameters={})
    assert data["solutions"] == examples
    assert data["formatTemplate"] == {"x": [[{"low": 1, "high": 8}] * 2] * 2}


def test_translate_empty_constraint_list():
    """Keep the variable declaration and solve statement even if the learner returns no constraints."""
    adapter = Adapter.__new__(Adapter)
    symbols = {"x": MznVar("x", Domain.int, [], [], 1, 5, True, None)}
    assert adapter.translate_to_minizinc({"constraints": []}, symbols) == "var 1..5: x;\nsolve satisfy;\n"


def test_translate_unknown_operator():
    """Report an unsupported CPMpy operator instead of dropping the constraint."""
    adapter = Adapter.__new__(Adapter)
    with pytest.raises(AdapterException, match="Unsupported CPMpy operator: 'unknown'"):
        adapter.translate_to_minizinc({"constraints": [{"operator": "unknown", "args": []}]}, {})


def test_partial_parser_enums_use_complete_declaration():
    """London keeps its position in CITY even when a solution omits Brighton."""
    evaluator = Evaluator.__new__(Evaluator)
    evaluator.adapter = None
    train = pd.DataFrame([
        {"instance": "CITY={Bristol, Brighton, London};", "example": "loc=[Bristol,London];", "actual_class": True},
        {"instance": "CITY={Bristol, Brighton, London};", "example": "loc=[Brighton,Bristol];", "actual_class": True},
    ])
    parsed, symbols = evaluator._parse_dzn_and_extract_symbols(train)
    adapter = Adapter.__new__(Adapter)
    data = adapter.prepare_training_data(parsed, symbols, 1)
    assert data["solutions"] == [{"loc": [1, 3]}, {"loc": [2, 1]}]
    assert data["formatTemplate"]["loc"] == [{"low": 1, "high": 3}] * 2
    assert data["inputData"]["CITY"] == [1, 2, 3]


def test_p019_style_enum_array_with_fractional_parameters():
    """Follow a small P019-style example from DZN to the translated constraint."""
    instance = "DEPT={A,B}; CITY={Bristol,Brighton,London}; cost=[0.0,1.5];"
    train = pd.DataFrame([
        {"instance": instance, "example": "loc=[A: Bristol,B: London];", "actual_class": True},
        {"instance": instance, "example": "loc=[A: London,B: London];", "actual_class": False},
    ])
    evaluator = Evaluator.__new__(Evaluator)
    evaluator.adapter = None
    parsed, symbols = evaluator._parse_dzn_and_extract_symbols(train)
    adapter = Adapter.__new__(Adapter)
    data = adapter.prepare_training_data(parsed, symbols, 1)
    assert data["inputData"]["cost"] == [0.0, 1.5]
    assert data["solutions"] == [{"loc": [1, 3]}]
    assert data["nonSolutions"] == data["tests"] == []
    assert data["formatTemplate"]["loc"] == [{"low": 1, "high": 3}] * 2
    rule = {"operator": "==", "args": [{"variable": "loc-1"}, {"number": 3}]}
    model = adapter.translate_to_minizinc({"constraints": [rule]}, symbols)
    assert "array[1..2] of var CITY: loc;" in model
    assert "constraint (enum2int(loc[2]) = 3);" in model


def test_scalar_parameters_and_nested_enum_arrays():
    """Use the same city codes for scalar values, parameters and nested arrays."""
    symbols = symbols_with(
        favorite=symbol("favorite", var=False, enum_type=Partial),
        routes=symbol("routes", [Collection.array], [{1, 2}], False, Partial),
        selected=symbol("selected", enum_type=Partial),
        loc=symbol("loc", [Collection.array, Collection.array], [{1, 2}, {1, 2}], enum_type=Partial),
    )
    parameters = {"CITY": set(City), "favorite": Partial.London, "routes": [Partial.London, Partial.Bristol]}
    data = prepare(symbols, [{"selected": Partial.London,
                              "loc": [[Partial.Bristol, Partial.London], [Partial.London, Partial.Bristol]]}], parameters)
    assert data["inputData"]["favorite"] == 3
    assert data["inputData"]["routes"] == [3, 1]
    assert data["solutions"][0] == {"selected": 3, "loc": [[1, 3], [3, 1]]}
    assert data["formatTemplate"]["selected"] == {"low": 1, "high": 3}


def test_enum_set_variables_and_parameter_arrays_of_sets():
    """Store set parameters as lists of members and set variables as membership bits."""
    symbols = symbols_with(
        hosts=symbol("hosts", [Collection.set], [set(Partial)], enum_type=Partial),
        groups=symbol("groups", [Collection.array, Collection.set], [{1, 2}, set(Partial)], enum_type=Partial),
        allowed=symbol("allowed", [Collection.array, Collection.set], [{1, 2}, set(Partial)], False, Partial),
    )
    parameters = {"CITY": set(City), "allowed": [{Partial.London}, {Partial.Bristol}]}
    data = prepare(symbols, [{"hosts": {Partial.London}, "groups": [set(), {Partial.Bristol, Partial.London}]}], parameters)
    assert data["inputData"]["allowed"] == [[3], [1]]
    assert data["solutions"][0]["hosts"] == [0, 0, 1]
    assert data["solutions"][0]["groups"] == [[0, 0, 0], [1, 0, 1]]
    assert data["formatTemplate"]["hosts"] == [{"low": 0, "high": 1}] * 3
    assert "var set of CITY: hosts;" == Adapter.minizinc_declaration(symbols["hosts"], symbols)
    assert "array[1..2] of set of CITY: allowed;" == Adapter.minizinc_declaration(symbols["allowed"], symbols)


@pytest.mark.parametrize("variable, expected", [
    ("selected-", "enum2int(selected)"),
    ("loc-1", "enum2int(loc[2])"),
    ("hosts-2", "bool2int(to_enum(CITY, 3) in hosts)"),
    ("groups-0-1", "bool2int(to_enum(CITY, 2) in groups[1])"),
    ("load-1", "load[2]"),
])
def test_enum_and_integer_references(variable, expected):
    """Check how a COUNT-CP name maps to a MiniZinc value, array entry or membership test."""
    symbols = symbols_with(
        selected=symbol("selected"),
        loc=symbol("loc", [Collection.array], [{1, 2}]),
        hosts=symbol("hosts", [Collection.set], [set(City)]),
        groups=symbol("groups", [Collection.array, Collection.set], [{1, 2}, set(City)]),
        load=MznVar("load", Domain.int, [Collection.array], [{1, 2}], 0, 10, True, None),
    )
    adapter = Adapter.__new__(Adapter)
    assert adapter.translate_single_var(variable, symbols) == expected


@pytest.mark.parametrize("indices, domain_indexes", [
    (set(City), [1, 2, 3]),
    (set(Enum("CityAxis", ["London", "Brighton"])), [2, 3]),
])
def test_named_enum_array_indices(indices, domain_indexes):
    """Use the same CITY indices in the array declaration and in every reference to it."""
    symbols = symbols_with(load=MznVar("load", Domain.int, [Collection.array], [indices], 0, 10, True, None))
    adapter = Adapter.__new__(Adapter)
    for position, index in enumerate(domain_indexes):
        assert adapter.translate_single_var(f"load-{position}", symbols) == f"load[to_enum(CITY, {index})]"
    index_values = ", ".join(f"to_enum(CITY, {index})" for index in domain_indexes)
    assert Adapter.minizinc_declaration(symbols["load"], symbols) == (
        f"array[{{{index_values}}}] of var 0..10: load;"
    )


def test_array_of_sets_parameter_is_not_mistaken_for_enum_declaration():
    """An array of allowed sets must not become the type of the selected city."""
    symbols = {
        "allowed": symbol("allowed", [Collection.array, Collection.set], [{1, 2}, set(City)], False),
        **symbols_with(selected=symbol("selected")),
    }
    assert Adapter.minizinc_declaration(symbols["selected"], symbols) == "var CITY: selected;"


def test_minizinc_enum_values_and_sets_keep_numeric_meaning():
    """Check that Gecode accepts the assignment with London and rejects the one with Bristol."""
    symbols = symbols_with(
        selected=symbol("selected"),
        loc=symbol("loc", [Collection.array], [{1, 2}]),
        hosts=symbol("hosts", [Collection.set], [set(City)]),
        groups=symbol("groups", [Collection.array, Collection.set], [{1, 2}, set(City)]),
        allowed=symbol("allowed", [Collection.array, Collection.set], [{1, 2}, set(City)], False),
    )
    constraints = [
        {"operator": "==", "args": [{"variable": "selected-"}, {"number": 3}]},
        {"operator": "==", "args": [{"variable": "loc-0"}, {"number": 1}]},
        {"operator": "==", "args": [{"variable": "hosts-2"}, {"number": 1}]},
        {"operator": "==", "args": [{"variable": "groups-0-1"}, {"number": 1}]},
    ]
    adapter = Adapter.__new__(Adapter)
    source = adapter.translate_to_minizinc({"constraints": constraints}, symbols)
    data = "CITY={Bristol,Brighton,London}; allowed=[{Bristol},{London}]; selected=London; loc=[Bristol,London]; hosts={London}; groups=[{Brighton},{}];"
    model = minizinc.Model()
    model.add_string(source + data)
    result = minizinc.Instance(minizinc.Solver.lookup("gecode"), model).solve(time_limit=timedelta(seconds=10))
    assert result.status.has_solution()
    bad_model = minizinc.Model()
    bad_model.add_string(source + data.replace("selected=London", "selected=Bristol"))
    bad = minizinc.Instance(minizinc.Solver.lookup("gecode"), bad_model).solve(time_limit=timedelta(seconds=10))
    assert bad.status == minizinc.Status.UNSATISFIABLE


def test_run_uses_learner_script_and_translates_its_output(tmp_path, monkeypatch, capsys):
    """Run the actual script with a small stand-in for the fork and Docker."""
    adapter = Adapter.__new__(Adapter)
    adapter.configuration = SimpleNamespace(run_timeout=30)
    adapter.local_data_dir = tmp_path
    adapter.container_tag = "countcp-test"
    adapter.container = Mock()
    script = adapter_path.parent / "src" / "learn_model.py"
    symbols = {"x": MznVar("x", Domain.int, [Collection.array], [{4, 5}], 1, 8, True, None)}
    train = pd.DataFrame([
        {"instance_obj": {}, "example_obj": {"x": [2, 5]}, "actual_class": True},
        {"instance_obj": {}, "example_obj": {"x": [1, 8]}, "actual_class": True},
    ])

    # Keep the fork out of the host environment. Only its public calls are replaced.
    instance = Mock()
    total = SimpleNamespace(name="sum", args=[SimpleNamespace(name="x-0"), SimpleNamespace(name="x-1")])
    model = SimpleNamespace(constraints=[SimpleNamespace(name="<=", args=[total, 9])])
    learner = SimpleNamespace(learn=Mock(), create_model=Mock(return_value=(model, None)))
    monkeypatch.setitem(sys.modules, "instance", SimpleNamespace(Instance=instance))
    monkeypatch.setitem(sys.modules, "learn", learner)

    def run_script(cmd, workdir):
        [input_path] = tmp_path.glob("fold_2_run_*.json")
        assert workdir == "/app"
        assert cmd == [
            "timeout", "--kill-after=2s", "30", "python", "-u",
            "/app/learn_model.py", f"/app/mpmmine-data/{input_path.name}",
        ]
        monkeypatch.setattr(sys, "argv", [str(script), str(input_path)])
        print("learner log")
        runpy.run_path(str(script), run_name="__main__")
        return SimpleNamespace(exit_code=0, output=capsys.readouterr().out.encode("utf-8"))

    adapter.container.exec_run.side_effect = run_script
    source = adapter.run(train, symbols, fold_id=2)
    instance.assert_called_once_with(0, {
        "inputData": {},
        "formatTemplate": {"x": [{"low": 1, "high": 8}] * 2},
        "solutions": [{"x": [2, 5]}, {"x": [1, 8]}],
        "nonSolutions": [], "tests": [],
    }, 0)
    learner.learn.assert_called_once_with([instance.return_value], training_size=None, symbolic=True)
    learner.create_model.assert_called_once_with(learner.learn.return_value, instance.return_value, propositional=False)
    assert "% learner log\n% === COUNT-CP JSON ===" in source
    assert '% {"constraints":' in source
    assert "constraint (sum([x[4], x[5]]) <= 9);" in source
    assert source.endswith("solve satisfy;\n")
    assert not list(tmp_path.glob("*.json"))


def test_timeout_124_survives_unlink_permission_error(tmp_path, caplog):
    """Report the timeout even if the input file is locked during cleanup."""
    adapter = Adapter.__new__(Adapter)
    adapter.configuration = SimpleNamespace(run_timeout=30)
    adapter.local_data_dir = tmp_path
    adapter.container_tag = "countcp-test"
    adapter.container = Mock()
    adapter.container.exec_run.return_value = SimpleNamespace(
        exit_code=124,
        output=b"last message from learner\n",
    )

    symbols = {"x": MznVar("x", Domain.int, [], [], 1, 5, True, None)}
    train = pd.DataFrame([
        {"instance_obj": {}, "example_obj": {"x": 2}, "actual_class": True},
    ])

    with caplog.at_level(logging.WARNING):
        with patch.object(
            Path, "unlink", autospec=True,
            side_effect=PermissionError("file locked"),
        ) as unlink:
            with pytest.raises(AdapterException, match="timed out after 30 seconds") as error:
                adapter.run(train, symbols, fold_id=1)

    adapter.container.exec_run.assert_called_once()
    assert "last message from learner" in str(error.value)

    # A locked input file must not hide the original timeout.
    [input_file] = tmp_path.glob("fold_1_run_*.json")
    unlink.assert_called_once_with(input_file, missing_ok=True)
    assert json.loads(input_file.read_text(encoding="utf-8"))["solutions"] == [{"x": 2}]

    assert any(
        record.levelno == logging.WARNING
        and str(input_file) in record.getMessage()
        and "file locked" in record.getMessage()
        for record in caplog.records
    )


@pytest.mark.parametrize("payload, message", [
    (None, "Expected a JSON object"),
    ([], "Expected a JSON object"),
    ({}, "Missing constraint list"),
    ({"constraints": {}}, "Missing constraint list"),
])
def test_invalid_output_structure(payload, message):
    """Reject learner output that is missing a list of constraints."""
    adapter = Adapter.__new__(Adapter)

    with pytest.raises(AdapterException, match=message):
        adapter.translate_to_minizinc(payload, {})


@pytest.mark.parametrize("node, message", [
    (42, "Expected an expression object"),
    ({"number": True}, "Expected a numeric value"),
    ({"number": float("inf")}, "Expected a finite value"),
    ({"boolean": "false"}, "Expected a boolean value"),
    ({"variable": 7}, "Expected a variable name"),
    ({"number": 1, "variable": "x"}, "Invalid expression fields"),
    ({"operator": "sum"}, "Invalid expression fields"),
    ({"operator": [], "args": []}, "Expected an operator name"),
    ({"operator": "sum", "args": "x"}, "Expected an argument list"),
    ({"operator": "abs", "args": [None]}, "Expected an expression object"),
])
def test_invalid_expression_structure(node, message):
    """Reject malformed nodes at the root and inside nested expressions."""
    adapter = Adapter.__new__(Adapter)

    with pytest.raises(AdapterException, match=message):
        adapter.translate_to_minizinc({"constraints": [node]}, {})
