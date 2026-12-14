"""GrowAcq adapter instance description for P003 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'S', 'domain': 'int', 'min': 9, 'max': 9, 'shape': None},
               {'name': 't', 'domain': 'int', 'min': 2, 'max': 2, 'shape': None},
               {'name': 'n', 'domain': 'int', 'min': 7, 'max': 7, 'shape': None},
               {'name': 'd',
                'domain': 'int',
                'min': 250,
                'max': 1100,
                'shape': (7,),
                'fixed': True,
                'values': [250, 255, 260, 500, 500, 800, 1100]},
               {'name': 'p', 'domain': 'int', 'min': 0, 'max': 5, 'shape': (7, 2)},
               {'name': 'R', 'domain': 'int', 'min': 50, 'max': 401, 'shape': (2,)},
               {'name': 'Production',
                'domain': 'int',
                'min': 450,
                'max': 452,
                'shape': None},
               {'name': 'Surplus',
                'domain': 'int',
                'min': 385,
                'max': 403,
                'shape': None}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P003M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
