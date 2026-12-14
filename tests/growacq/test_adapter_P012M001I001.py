"""GrowAcq adapter instance description for P012 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED_SCALARS = [{'name': 'num_work', 'domain': 'int', 'min': 186, 'max': 186, 'shape': None},
 {'name': 'num_shifts', 'domain': 'int', 'min': 3829, 'max': 3829, 'shape': None},
 {'name': 'min_num_shifts', 'domain': 'int', 'min': 26, 'max': 26, 'shape': None},
 {'name': 'x', 'domain': 'int', 'min': 0, 'max': 1, 'shape': (3829,)},
 {'name': 'tot_shifts', 'domain': 'int', 'min': 34, 'max': 34, 'shape': None}]


def get_train_and_symbols(mpmmine: MPMMine, instance_id: str):
    instance = mpmmine[instance_id]
    data = pd.DataFrame(columns=["instance", "example", "actual_class"])
    data["example"] = [s.dzn for s in instance.solutions[:10]]  # at most 10 examples
    data["instance"] = instance.dzn
    data["actual_class"] = True

    evaluator = Evaluator.__new__(Evaluator)
    train, symbols = evaluator._parse_dzn_and_extract_symbols(data)
    return train, symbols


def test_instance_description(mpmmine: MPMMine):
    train, symbols = get_train_and_symbols(mpmmine, "P012M001I001")
    growacq = Adapter.__new__(Adapter)
    desc = growacq._instance_description(symbols, train)
    assert [v for v in desc["variables"] if v["domain"] != "bool"] == EXPECTED_SCALARS
    shifts = next(v for v in desc["variables"] if v["name"] == "shifts")
    assert shifts["shape"] == [3829, 186]
    assert shifts["fixed"] is True
    values = shifts["values"]
    assert len(values) == 3829
    assert all(len(row) == 186 for row in values)
    assert all(v in (0, 1) for row in values for v in row)
    row_sums = [sum(row) for row in values]
    assert min(row_sums) == 3
    assert max(row_sums) == 13
