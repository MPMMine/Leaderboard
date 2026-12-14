"""GrowAcq adapter instance description for P014 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'n', 'domain': 'int', 'min': 5, 'max': 5, 'shape': None},
               {'name': 'cost',
                'domain': 'int',
                'min': 32,
                'max': 55,
                'shape': (5,),
                'fixed': True,
                'values': [55, 48, 42, 38, 32]},
               {'name': 'max_supply',
                'domain': 'int',
                'min': 7000,
                'max': 15000,
                'shape': (5,),
                'fixed': True,
                'values': [8000, 7000, 10000, 12000, 15000]},
               {'name': 'yields',
                'domain': 'int',
                'min': 0,
                'max': 1,
                'shape': (5, 3),
                'fixed': True,
                'values': [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 1]]},
               {'name': 'sulfur',
                'domain': 'int',
                'min': 0,
                'max': 0,
                'shape': (5,),
                'fixed': True,
                'values': [0, 0, 0, 0, 0]},
               {'name': 'labor',
                'domain': 'int',
                'min': 0,
                'max': 0,
                'shape': (5,),
                'fixed': True,
                'values': [0, 0, 0, 0, 0]},
               {'name': 'total_cap',
                'domain': 'int',
                'min': 30000,
                'max': 30000,
                'shape': None},
               {'name': 'budget',
                'domain': 'int',
                'min': 1500000,
                'max': 1500000,
                'shape': None},
               {'name': 'max_labor',
                'domain': 'int',
                'min': 2500,
                'max': 2500,
                'shape': None},
               {'name': 'max_sulfur',
                'domain': 'int',
                'min': 1000,
                'max': 1000,
                'shape': None},
               {'name': 'price',
                'domain': 'int',
                'min': 90,
                'max': 145,
                'shape': (3,),
                'fixed': True,
                'values': [130, 145, 90]},
               {'name': 'min_req',
                'domain': 'int',
                'min': 2000,
                'max': 5000,
                'shape': (3,),
                'fixed': True,
                'values': [5000, 4000, 2000]},
               {'name': 'amount_to_process',
                'domain': 'int',
                'min': 0,
                'max': 12000,
                'shape': (5,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P014M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
