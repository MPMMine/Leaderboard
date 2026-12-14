"""GrowAcq adapter instance description for P008 (M001/I001)."""

import pandas as pd
from mpmmine.dataset import MPMMine

from algorithms.GrowAcq.adapter import Adapter
from mpmmine.evaluator.evaluator import Evaluator

EXPECTED = {'variables': [{'name': 'n_items', 'domain': 'int', 'min': 6, 'max': 6, 'shape': None},
               {'name': 'max_rolls',
                'domain': 'int',
                'min': 25,
                'max': 25,
                'shape': None},
               {'name': 'roll_width',
                'domain': 'int',
                'min': 150,
                'max': 150,
                'shape': None},
               {'name': 'item_widths',
                'domain': 'int',
                'min': 22,
                'max': 82,
                'shape': (6,),
                'fixed': True,
                'values': [82, 69, 51, 50, 34, 22]},
               {'name': 'demand',
                'domain': 'int',
                'min': 5,
                'max': 15,
                'shape': (6,),
                'fixed': True,
                'values': [8, 10, 5, 12, 7, 15]},
               {'name': 'use', 'domain': 'int', 'min': 1, 'max': 1, 'shape': (25,)},
               {'name': 'cut', 'domain': 'int', 'min': 0, 'max': 6, 'shape': (6, 25)}]}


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
    train, symbols = get_train_and_symbols(mpmmine, "P008M001I001")
    growacq = Adapter.__new__(Adapter)
    assert growacq._instance_description(symbols, train) == EXPECTED
