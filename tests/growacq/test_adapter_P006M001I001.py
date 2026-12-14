"""GrowAcq adapter instance description for P006 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'deck_width',
                'domain': 'int',
                'min': 5,
                'max': 5,
                'shape': None},
               {'name': 'deck_length',
                'domain': 'int',
                'min': 5,
                'max': 5,
                'shape': None},
               {'name': 'n_containers',
                'domain': 'int',
                'min': 3,
                'max': 3,
                'shape': None},
               {'name': 'n_classes',
                'domain': 'int',
                'min': 2,
                'max': 2,
                'shape': None},
               {'name': 'width',
                'domain': 'int',
                'min': 2,
                'max': 5,
                'shape': (3,),
                'fixed': True,
                'values': [5, 2, 3]},
               {'name': 'length',
                'domain': 'int',
                'min': 1,
                'max': 4,
                'shape': (3,),
                'fixed': True,
                'values': [1, 4, 4]},
               {'name': 'class',
                'domain': 'int',
                'min': 1,
                'max': 1,
                'shape': (3,),
                'fixed': True,
                'values': [1, 1, 1]},
               {'name': 'separation',
                'domain': 'int',
                'min': 0,
                'max': 0,
                'shape': (2, 2),
                'fixed': True,
                'values': [[0, 0], [0, 0]]},
               {'name': 'Left', 'domain': 'int', 'min': 0, 'max': 4, 'shape': (3,)},
               {'name': 'Right', 'domain': 'int', 'min': 1, 'max': 5, 'shape': (3,)},
               {'name': 'Bottom', 'domain': 'int', 'min': 0, 'max': 4, 'shape': (3,)},
               {'name': 'Top', 'domain': 'int', 'min': 1, 'max': 5, 'shape': (3,)},
               {'name': 'orientation',
                'domain': 'int',
                'min': 1,
                'max': 2,
                'shape': (3,)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P006M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
