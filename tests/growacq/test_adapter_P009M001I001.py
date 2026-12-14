"""GrowAcq adapter instance description for P009 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'N', 'domain': 'int', 'min': 8, 'max': 8, 'shape': None},
               {'name': 'L', 'domain': 'int', 'min': 10, 'max': 10, 'shape': None},
               {'name': 'r',
                'domain': 'int',
                'min': 1,
                'max': 2,
                'shape': (8,),
                'fixed': True,
                'values': [1, 2, 1, 1, 1, 1, 1, 1]},
               {'name': 'x', 'domain': 'int', 'min': 0, 'max': 10, 'shape': (8,)},
               {'name': 'y', 'domain': 'int', 'min': 0, 'max': 10, 'shape': (8,)},
               {'name': 'z', 'domain': 'int', 'min': 0, 'max': 10, 'shape': (8,)},
               {'name': 'use', 'domain': 'int', 'min': 0, 'max': 1, 'shape': (8,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P009M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
