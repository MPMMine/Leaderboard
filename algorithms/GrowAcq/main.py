import json
import sys

import cpmpy as cp
from pycona import ProblemInstance, GrowAcq, langDist

from oracle import LeaderboardOracle


def _nesting_depth(value) -> int:
    """The nesting depth of a (possibly nested) list of values: 0 for a scalar, 1 for a flat list, and so on."""
    depth = 0
    while isinstance(value, list):
        depth += 1
        value = value[0] if value else None
    return depth


def build_variables(description):
    """
    Rebuild the variables from the serialized description produced by the adapter. Each entry holds the symbol
    name, its domain ("int" or "bool"), the integer bounds, and, for array symbols, the index dimensions. A set
    is described by its binary indicator variables. Array and scalar variables are flattened into a single list
    of CPMpy variables, which is the form the ProblemInstance consumes. Entries marked fixed, i.e. a set
    parameter's membership and an array parameter's values, are returned as the constraints pinning them.
    """
    variables = []
    fixed = []
    for entry in description["variables"]:
        name, domain = entry["name"], entry["domain"]
        shape = tuple(entry["shape"]) if entry.get("shape") else None
        if domain == "int":
            var = cp.intvar(entry["min"], entry["max"], shape=shape if shape else 1, name=name)
        elif domain == "bool":
            var = cp.boolvar(shape=shape if shape else 1, name=name)
        else:
            raise ValueError(f"Unsupported domain {domain!r} for variable {name!r}")
        flat = list(var.flatten()) if hasattr(var, "flatten") else [var]
        variables.extend(flat)
        if entry.get("fixed"):
            # A fixed parameter (a set's membership or an array's values) is pinned to the instance data
            values = entry["values"]
            depth = _nesting_depth(values)
            if depth > 2:
                raise ValueError(f"Values of fixed variable {name!r} are {depth}-dimensional; "
                                 f"the pinning supports at most 2D arrays")
            flat_values = [v for row in values for v in row] if depth == 2 else values
            if len(flat) != len(flat_values):
                raise ValueError(f"Fixed variable {name!r} declares {len(flat)} elements but carries "
                                 f"{len(flat_values)} values")
            fixed.extend(v == val for v, val in zip(flat, flat_values))
    return variables, fixed


def main():
    input_path, output_path = sys.argv[1], sys.argv[2]
    with open(input_path) as f:
        description = json.load(f)

    variables, fixed = build_variables(description)
    instance = ProblemInstance(variables=variables, language=langDist, init_cl=fixed,
                               name=description.get("name", ""))
    oracle = LeaderboardOracle(instance)
    learned = GrowAcq().learn(instance=instance, oracle=oracle)

    # The raw learned constraints are written as-is to the path passed by the adapter; their conversion to
    # MiniZinc happens there
    with open(output_path, "w") as f:
        for constraint in learned.cl:
            f.write(f"{constraint}\n")


if __name__ == "__main__":
    main()