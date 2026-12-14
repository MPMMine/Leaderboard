"""GrowAcq adapter instance description for P007 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'n', 'domain': 'int', 'min': 15, 'max': 15, 'shape': None},
               {'name': 'capacity',
                'domain': 'int',
                'min': 100,
                'max': 100,
                'shape': None},
               {'name': 'profit',
                'domain': 'int',
                'min': 8,
                'max': 60,
                'shape': (15,),
                'fixed': True,
                'values': [10, 25, 12, 40, 30, 8, 15, 50, 22, 18, 60, 35, 10, 45, 20]},
               {'name': 'size',
                'domain': 'int',
                'min': 10,
                'max': 80,
                'shape': (15,),
                'fixed': True,
                'values': [20, 30, 10, 50, 35, 15, 25, 60, 30, 25, 80, 45, 15, 55, 30]},
               {'name': 'x', 'domain': 'int', 'min': 0, 'max': 1, 'shape': (15,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P007M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
