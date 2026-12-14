# COUNT-CP

The adapter runs COUNT-CP - an algorithm that learns constraints from feasible examples using the generate-and-aggregate method. It runs the [linked fork](https://github.com/MPMMine/ML-KULeuven-COUNT-CP)
in Docker and returns a MiniZinc model for each fold.

## Dependencies and execution

Follow the [Leaderboard README](../../README.md) to set up the host. The evaluator uses Gurobi to verify whether test examples satisfy the learned constraints and Gecode to count solutions of the learned model. A valid Gurobi license is required on the host. The COUNT-CP container itself does not require one.

Make sure `mzn-analyse` is available on the host `PATH` to calculate the `Size` and `CompressionRatio` measures.

The [Dockerfile](Dockerfile) installs CPMpy, SymPy and NumPy in a Python 3.14 image. COUNT-CP itself does not need a Gurobi license in the container. During the build, a small patch to algorithms `learn.py` file is applied. It prevents the generation of pairs in groups with only one element.

For a short test, you may execute the following command, replacing the dataset path with your local copy.

```bash
PYTHONPATH=src python src/mpmmine/run_benchmark.py \
  --executor thread --algorithm COUNT-CP --instance P019M001I001 \
  --train 8 -- /path/to/database.sqlite
```

The [learn_model](src/learn_model.py) script uses all feasible examples selected by Leaderboard for each fold (`training_size=None`, `symbolic=True`) and builds the CPMpy model.

## Input translation

For each fold, the adapter writes one temporary JSON file. For example, an instance with a parameter `n = 2` and two feasible solution values of an array `x` gives the following input.

```json
{
  "inputData": {"n": 2},
  "solutions": [{"x": [2, 5]}, {"x": [1, 8]}],
  "formatTemplate": {
    "x": [{"low": 1, "high": 8}, {"low": 1, "high": 8}]
  },
  "nonSolutions": [],
  "tests": []
}
```
`inputData` contains the parameters, `solutions` decision variable values and `formatTemplate` describes the domain of each decision variable. Its two entries for `x` correspond to the two array positions, not two different values from solutions. Both use the minimum and maximum values observed across the whole array during training. COUNT-CP learns from feasible assignments only, and Leaderboard handles the model evaluation, so `nonSolutions` and `tests` fields remain empty.

## Output translation

The [learn_model](src/learn_model.py) returns the CPMpy constraints as JSON expression trees. Based on that, the [adapter](adapter.py) builds MiniZinc declarations from the symbols supplied by Leaderboard and translates each constraint. The model includes the raw learner output as comments and ends with `solve satisfy;`.

## Known limitations

- Feasible examples within a fold must contain the same decision variables. Each variable must have the same shape across examples after encoding. All rows of a matrix must have the same length.
- The adapter accepts floating-point parameters but rejects floating-point decision variables.
- COUNT-CP supports up to two dimensions per decision variable after encoding. Sets are represented as bit vectors, which adds one dimension. Therefore, arrays of sets are supported, but matrices of sets are not.

## Tests

Run `PYTHONPATH=src python -m pytest -q tests/count_cp/` from the project root.
The tests simulate Docker and the learner. The benchmark command above runs the actual algorithm.

## Reference

\[1] Mohit Kumar, Samuel Kolb and Tias Guns, "Learning Constraint Programming Models from Data Using Generate-And-Aggregate," *28th International Conference on Principles and Practice of Constraint Programming* (2022), [doi:10.4230/LIPIcs.CP.2022.29](https://doi.org/10.4230/LIPIcs.CP.2022.29).
