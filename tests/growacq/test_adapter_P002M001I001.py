"""GrowAcq adapter instance description for P002 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'n_cars',
                'domain': 'int',
                'min': 100,
                'max': 100,
                'shape': None},
               {'name': 'n_classes',
                'domain': 'int',
                'min': 18,
                'max': 18,
                'shape': None},
               {'name': 'n_options',
                'domain': 'int',
                'min': 5,
                'max': 5,
                'shape': None},
               {'name': 'maxCars',
                'domain': 'int',
                'min': 1,
                'max': 2,
                'shape': (5,),
                'fixed': True,
                'values': [1, 2, 1, 2, 1]},
               {'name': 'blockSize',
                'domain': 'int',
                'min': 2,
                'max': 5,
                'shape': (5,),
                'fixed': True,
                'values': [2, 3, 3, 5, 5]},
               {'name': 'carQuantities',
                'domain': 'int',
                'min': 1,
                'max': 12,
                'shape': (18,),
                'fixed': True,
                'values': [5, 3, 7, 1, 10, 2, 11, 5, 4, 6, 12, 1, 1, 5, 9, 5, 12, 1]},
               {'name': 'optionsRequired',
                'domain': 'int',
                'min': 0,
                'max': 1,
                'shape': (18, 5),
                'fixed': True,
                'values': [[1, 1, 0, 0, 1],
                           [1, 1, 0, 1, 0],
                           [1, 1, 1, 0, 0],
                           [0, 1, 1, 1, 0],
                           [1, 1, 0, 0, 0],
                           [1, 0, 0, 0, 1],
                           [1, 0, 0, 1, 0],
                           [1, 0, 1, 0, 0],
                           [0, 1, 0, 0, 1],
                           [0, 1, 0, 1, 0],
                           [0, 1, 1, 0, 0],
                           [0, 0, 1, 0, 1],
                           [0, 0, 1, 1, 0],
                           [1, 0, 0, 0, 0],
                           [0, 1, 0, 0, 0],
                           [0, 0, 0, 0, 1],
                           [0, 0, 0, 1, 0],
                           [0, 0, 1, 0, 0]]},
               {'name': 'slot', 'domain': 'int', 'min': 1, 'max': 18, 'shape': (100,)},
               {'name': 'setup',
                'domain': 'int',
                'min': 0,
                'max': 1,
                'shape': (5, 100)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P002M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
