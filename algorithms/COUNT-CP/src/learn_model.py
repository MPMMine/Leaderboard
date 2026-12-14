import json
import numbers
import sys

from instance import Instance
from learn import create_model, learn

#Required disclaimer
#The code below was written with the help of an AI model
def serialize(expression):
    '''
    Parses through CPMpy tree to create a dict to make conversion to MiniZinc easier.
    Numbers, booleans and variable names become leaves. Operators contain their name and a list of recursively serialized arguments.

    examplary output of serialize for a constraint adding p-0-0 and p-0-1 and comparing their sum with 17 is represented as:
    {
      "operator": "<=",
      "args": [
        {
          "operator": "sum",
          "args": [{"variable": "p-0-0"}, {"variable": "p-0-1"}]
        },
        {"number": 17}
      ]
    }
    '''
    if isinstance(expression, bool):
        return {"boolean": expression}
    if isinstance(expression, numbers.Integral):
        return {"number": int(expression)}
    if isinstance(expression, numbers.Real):
        return {"number": float(expression)}

    arguments = getattr(expression, "args", None)
    if arguments is not None:
        return {
            "operator": expression.name,
            "args": [serialize(argument) for argument in arguments],
        }

    name = getattr(expression, "name", None)
    if isinstance(name, str):
        return {"variable": name}
    raise TypeError(f"Unsupported CPMpy expression: {expression!r}")


def main(input_path: str) -> None:
    with open(input_path, encoding="utf-8") as file:
        data = json.load(file)

    instance = Instance(0, data, 0)
    bounds = learn([instance], training_size=None, symbolic=True)
    model, _ = create_model(bounds, instance, propositional=False)

    print("=== COUNT-CP JSON ===")
    print(json.dumps({"constraints": [serialize(c) for c in model.constraints]}))


if __name__ == "__main__":
    main(sys.argv[1])