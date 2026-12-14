# GrowAcq

This is the adapter for the GrowAcq algorithm [[1,2]](#references). GrowAcq is a meta-algorithm for interactive constraint acquisition that invokes an inner constraint acquisition (CA) algorithm on an increasingly large subset of the variables, each time using a growing subset of the potentially huge bias, which reduces the number of queries needed to learn the model. The adapter drives GrowAcq from [PyConA](https://github.com/CPMpy/PyConA), a CPMpy-based library for constraint acquisition that exposes the query-answering oracle as a pluggable component; the algorithm models with CPMpy and solves with the OR-Tools CP-SAT solver.

## Dependencies

* [PyConA](https://github.com/CPMpy/PyConA), a CPMpy-based library for constraint acquisition, installed from pip (`pycona==0.4.3`) in the image; it pulls in CPMpy with the OR-Tools CP-SAT solver, scikit-learn, and networkx.
* The `python:3.12-slim` Docker image.

## Bridging the oracle

GrowAcq is an interactive algorithm: it learns the model by posing membership and partial queries that an oracle must answer. The adapter bridges these queries between the algorithm running in the container and the oracle on the host over the Docker exec stream, as JSON lines:

* `oracle.py` defines `LeaderboardOracle`, a PyConA `Oracle` that writes each query to the standard output of the process and reads the answer back from the standard input.
* `main.py` is the entry point that starts the learning process: it rebuilds the decision variables from the input file passed as its first argument, runs GrowAcq with `LeaderboardOracle`, and writes the raw learned constraints (CPMpy form, not yet MiniZinc) to the output file path passed as its second argument.
* `adapter.py` serializes the problem instance, runs the entry point with run-unique input and output file names sharing one suffix, receives the queries, converts the learned constraints to MiniZinc, prepending the algorithm's stderr as comments, and removes both files in a `finally` block so that no stale file is left behind. `Adapter._answer_query`, which should answer them from the reference MP model, raises `NotImplementedError` for now; it will be served by the Leaderboard's online learning oracle.

## References

\[1] Dimosthenis Tsouros, Senne Berden, Tias Guns, Learning to Learn in Interactive Constraint Acquisition, AAAI 2024, [doi:10.1609/aaai.v38i8.28655](https://doi.org/10.1609/aaai.v38i8.28655).

\[2] Dimosthenis C. Tsouros, Senne Berden, Tias Guns, Guided Bottom-Up Interactive Constraint Acquisition, CP 2023, [doi:10.4230/LIPIcs.CP.2023.36](https://doi.org/10.4230/LIPIcs.CP.2023.36).