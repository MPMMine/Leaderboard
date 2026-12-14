"""GrowAcq adapter instance description for P010 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'n_fac', 'domain': 'int', 'min': 8, 'max': 8, 'shape': None},
               {'name': 'n_cust', 'domain': 'int', 'min': 12, 'max': 12, 'shape': None},
               {'name': 'fixed_cost',
                'domain': 'int',
                'min': 400,
                'max': 2000,
                'shape': (8,),
                'fixed': True,
                'values': [400, 450, 1200, 1300, 500, 1500, 600, 2000]},
               {'name': 'capacity',
                'domain': 'int',
                'min': 200,
                'max': 800,
                'shape': (8,),
                'fixed': True,
                'values': [200, 200, 400, 450, 250, 600, 300, 800]},
               {'name': 'demand',
                'domain': 'int',
                'min': 80,
                'max': 250,
                'shape': (12,),
                'fixed': True,
                'values': [150, 120, 200, 80, 180, 250, 100, 90, 140, 110, 120, 90]},
               {'name': 'dist_cost',
                'domain': 'int',
                'min': 1,
                'max': 10,
                'shape': (8, 12),
                'fixed': True,
                'values': [[2, 6, 3, 8, 4, 9, 2, 7, 3, 4, 5, 3],
                           [5, 1, 6, 2, 8, 3, 7, 1, 7, 2, 3, 8],
                           [3, 4, 1, 6, 2, 7, 4, 3, 1, 6, 2, 7],
                           [8, 3, 6, 1, 8, 2, 6, 4, 9, 1, 4, 3],
                           [2, 7, 4, 9, 1, 10, 3, 7, 2, 6, 8, 1],
                           [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4],
                           [2, 8, 2, 9, 3, 8, 1, 8, 5, 6, 1, 4],
                           [3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3]]},
               {'name': 'open', 'domain': 'int', 'min': 1, 'max': 1, 'shape': (8,)},
               {'name': 'satisfied',
                'domain': 'int',
                'min': 0,
                'max': 1,
                'shape': (8, 12)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P010M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
