# GrowAcq

This is the adapter for the GrowAcq algorithm [[1]](#references). GrowAcq is a meta-algorithm for interactive constraint 
acquisition that invokes an inner constraint acquisition (CA) algorithm on an increasingly large subset of variables, 
each time using a growing subset of the potentially huge bias, which reduces the number of queries needed to learn the 
model. The adapter uses the implementation in the `AAAI2024` directory of the [linked fork](https://github.com/MPMMine/Dimosts-ActiveConLearn); the algorithm is 
written in Python on top of the CPMpy modeling library and
solves with the OR-Tools CP-SAT solver.

### Development discontinued.
The GrowAcq implementation does not accept arbitrary training data: it is welded to the 
predefined benchmarks shipped with the original code, and it does not expose an interface for an external oracle for 
query answering. Adapting the GrowAcq implementation to the Leaderboard would require a major rewrite, which is against 
the rules of the Leaderboard. The adapter therefore cannot fulfill its intended purpose and is kept in the repository 
for historical reference only.

## Dependencies

* [Fork](https://github.com/MPMMine/Dimosts-ActiveConLearn) of the original ActiveConLearn repository.
* The `python:3.8-slim` Docker image; the reference experiments were run with Python 3.8.
* CPMpy, scikit-learn, OR-Tools, and numpy, installed via pip in the image. CPMpy is pinned to 0.9.21, see [Known issues](#known-issues).

## Known issues

### The CPMpy version pin

The Docker image pins CPMpy to 0.9.21. Starting with CPMpy 0.9.22, the behavior of `sum()` over numpy arrays changed, 
which breaks the acquisition loop in the reference implementation (the `findScope2` function in `ConAcq.py`) with 
`ValueError: The truth value of an array with more than one element is ambiguous`. Upgrading CPMpy would require 
modifying the reference implementation.

## References

\[1] Dimosthenis Tsouros, Senne Berden, Tias Guns, Learning to Learn in Interactive Constraint Acquisition, AAAI 2024, 
[doi:10.1609/aaai.v38i8.28655](https://doi.org/10.1609/aaai.v38i8.28655).