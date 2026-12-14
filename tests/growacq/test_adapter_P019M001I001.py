"""GrowAcq adapter instance description for P019 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'DEPT',
                'domain': 'bool',
                'fixed': True,
                'shape': [5],
                'values': [1, 1, 1, 1, 1]},
               {'name': 'CITY',
                'domain': 'bool',
                'fixed': True,
                'shape': [3],
                'values': [1, 1, 1]},
               {'name': 'max_dept', 'domain': 'int', 'min': 3, 'max': 3, 'shape': None},
               {'name': 'benefits',
                'domain': 'int',
                'min': 0,
                'max': 20,
                'shape': (5, 3),
                'fixed': True,
                'values': [[10, 10, 0],
                           [15, 20, 0],
                           [10, 15, 0],
                           [20, 15, 0],
                           [5, 15, 0]]},
               {'name': 'comm_quantity',
                'domain': 'int',
                'min': 0,
                'max': 2,
                'shape': (5, 5),
                'fixed': True,
                'values': [[0, 0, 1, 2, 0],
                           [0, 0, 1, 1, 0],
                           [1, 1, 0, 0, 2],
                           [2, 1, 0, 0, 1],
                           [0, 0, 2, 1, 0]]},
               {'name': 'comm_cost',
                'domain': 'int',
                'min': 5,
                'max': 14,
                'shape': (3, 3),
                'fixed': True,
                'values': [[5, 14, 13], [14, 5, 9], [13, 9, 10]]},
               {'name': 'loc', 'domain': 'int', 'min': 1, 'max': 3, 'shape': (5,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P019M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
