import json
import sys

from pycona.answering_queries import Oracle


class LeaderboardOracle(Oracle):
    """
    Oracle that forwards the queries of the CA system to the Leaderboard adapter through the standard
    input and output of the process as JSON lines, and reads the answers back.

    Each query is a JSON object with a "type" field and a payload specific to that query type. The answer
    is a JSON object with a single "answer" field holding a boolean. The protocol is designed to extend to
    further query types (equivalence, preference, qualitative) without changing the framing.

    The instance is held to read the current assignment when answering membership queries: the CA system
    passes only the scope Y, while the values of the variables are kept in the instance.
    """

    def __init__(self, instance):
        super().__init__()
        self._instance = instance

    def _post(self, query: dict) -> bool:
        sys.stdout.write(json.dumps(query) + "\n")
        sys.stdout.flush()
        return bool(json.loads(sys.stdin.readline())["answer"])

    def answer_membership_query(self, Y):
        values = self._instance.variables.value()
        variables = list(self._instance.variables.flatten())
        scope = set(Y)
        assignment = {v.name: int(values[i]) for i, v in enumerate(variables) if v in scope}
        return self._post({"type": "membership", "assignment": assignment})

    def answer_recommendation_query(self, c):
        return self._post({"type": "recommendation", "constraint": str(c)})

    def answer_generalization_query(self, C):
        return self._post({"type": "generalization", "constraints": [str(c) for c in C]})