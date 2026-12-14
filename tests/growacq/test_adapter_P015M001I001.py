"""GrowAcq adapter instance description for P015 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'num_ingredients',
                'domain': 'int',
                'min': 4,
                'max': 4,
                'shape': None},
               {'name': 'num_nutrients',
                'domain': 'int',
                'min': 2,
                'max': 2,
                'shape': None},
               {'name': 'cost',
                'domain': 'int',
                'min': 0,
                'max': 0,
                'shape': (4,),
                'fixed': True,
                'values': [0, 0, 0, 0]},
               {'name': 'comp',
                'domain': 'int',
                'min': 0,
                'max': 0,
                'shape': (4, 2),
                'fixed': True,
                'values': [[0, 0], [0, 0], [0, 0], [0, 0]]},
               {'name': 'min_req',
                'domain': 'int',
                'min': 5,
                'max': 12,
                'shape': (2,),
                'fixed': True,
                'values': [12, 5]},
               {'name': 'max_req',
                'domain': 'int',
                'min': 15,
                'max': 20,
                'shape': (2,),
                'fixed': True,
                'values': [20, 15]},
               {'name': 'total_weight',
                'domain': 'int',
                'min': 100,
                'max': 100,
                'shape': None},
               {'name': 'Grains',
                'domain': 'bool',
                'fixed': True,
                'shape': [2],
                'values': [1, 1]},
               {'name': 'amount', 'domain': 'int', 'min': 0, 'max': 97, 'shape': (4,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P015M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
