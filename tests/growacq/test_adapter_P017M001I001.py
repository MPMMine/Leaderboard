"""GrowAcq adapter instance description for P017 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'n', 'domain': 'int', 'min': 4, 'max': 4, 'shape': None},
               {'name': 'total_black_balls',
                'domain': 'int',
                'min': 15,
                'max': 15,
                'shape': None},
               {'name': 'balls', 'domain': 'int', 'min': 0, 'max': 1, 'shape': (64,)},
               {'name': 'lines', 'domain': 'int', 'min': 0, 'max': 1, 'shape': (76,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P017M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
