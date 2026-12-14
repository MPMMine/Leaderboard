import json
import logging
import re
import shutil
import tempfile
import textwrap
import uuid
from enum import Enum
from pathlib import Path
from typing import override

import docker
import pandas as pd

from mpmmine.evaluator.adapter import AbstractAdapter, AdapterException, Collection, Domain, MznVar
from mpmmine.evaluator.configuration import Configuration


class Adapter(AbstractAdapter):
    """
    The adapter class acts as a middleman between the MPMMine structure and the GrowAcq algorithm running in the
    container on top of the pycona library.

    MPMMine provides symbol objects (MznVar), parameters, example solutions and requires a MiniZinc output.
    GrowAcq, in turn, is an interactive constraint acquisition system: it poses membership and partial queries
    that must be answered by an oracle. The adapter serializes the problem into the container, runs the pycona
    entry point, and bridges the algorithm's queries with the oracle over the container's standard input and
    output.

    CPMpy, the modeling library behind pycona, supports only integer and boolean variables. Therefore, all
    conversions of the MPMMine symbols to the format accepted by the algorithm happen here: floats become integers
    over their (rounded) bounds, enums become integers over 1..arity, parameters become variables with a fixed
    domain, array parameters are pinned to their instance values, and sets become arrays of binary indicator
    variables. The learned constraints are converted back to MiniZinc, with set indicators turned into membership
    tests and array indices shifted to 1-based.
    """

    container: docker.models.containers.Container

    @override
    def __init__(self, configuration: Configuration):
        super().__init__(configuration)

        logging.info(f"Starting {self.container_tag} docker container...")

        # The data directory exchanges the serialized problem and the learned model with the container
        self.local_data_dir = Path(tempfile.mkdtemp(prefix="mpmmine_data_", suffix="_GrowAcq"))
        self.local_data_dir.chmod(0o777)
        self.container = self.docker_client.containers.run(
            image=self.image_tag,
            name=self.container_tag,
            detach=True,
            volumes={
                str(self.local_data_dir.resolve()): {"bind": "/app/data", "mode": "rw"},
            },
        )

    @override
    def run(self, train_data: pd.DataFrame, symbols: dict[str, MznVar], fold_id: int) -> str:
        # The algorithm leaves its raw constraints behind, which are not MiniZinc yet, hence the .txt suffix. The
        # input and the output file names share a run-unique suffix, so that a stale file from an earlier run can
        # never be mistaken for the current one.
        run_id = uuid.uuid4().hex
        input_name = f"input-{run_id}.json"
        output_name = f"output-{run_id}.txt"
        description = self._instance_description(symbols, train_data)
        # The name identifies the evaluated instance in the algorithm's display of the problem
        description["name"] = (f"MPMMine-{self.configuration.problem_id}{self.configuration.model_id}"
                               f"{','.join(self.configuration.instance_ids)}")
        (self.local_data_dir / input_name).write_text(json.dumps(description))
        stderr: list[str] = []
        try:
            self._run_with_oracle(input_name, output_name, stderr)
            constraints = (self.local_data_dir / output_name).read_text()
            return self._translate_output(symbols, constraints, "".join(stderr))
        except Exception as e:
            # The algorithm's stderr carries the reason it stopped, e.g. the traceback of an abort
            raise AdapterException(
                f"The GrowAcq run failed: {e}\nThe container's stderr follows:\n{''.join(stderr)}") from e
        finally:
            # Remove the files whether the run succeeded or raised, so no stale file is ever left behind
            (self.local_data_dir / input_name).unlink(missing_ok=True)
            (self.local_data_dir / output_name).unlink(missing_ok=True)

    def _instance_description(self, symbols: dict[str, MznVar], train_data: pd.DataFrame) -> dict:
        """
        Serialize the problem instance for the container. The data matches the input format of the algorithm:
        every symbol becomes an integer or boolean variable, with parameters advertised as variables with a fixed
        domain and sets as binary indicator variables over their members.
        """
        variables = []
        for symbol in symbols.values():
            is_set = Collection.set in symbol.collection
            if is_set:
                variables.append(self._set_description(symbol, train_data))
            else:
                variables.append(self._scalar_description(symbol, train_data))
        return {"variables": variables}

    @staticmethod
    def _scalar_description(symbol: MznVar, train_data: pd.DataFrame) -> dict:
        """
        Describe a scalar or array symbol as an integer or boolean variable. Floats are converted to integers over
        their rounded bounds, enums to integers over 1..arity, and parameters to variables with a fixed domain. A
        non-set array parameter is pinned to its instance values, rounded to integers like its bounds; scalars are
        left free, since their single-valued bounds already fix them.
        """
        shape = tuple((max(dim) - min(dim) + 1) for dim in symbol.indices) if symbol.indices else None
        match symbol.domain:
            case Domain.int:
                description = {"name": symbol.name, "domain": "int", "min": symbol.min, "max": symbol.max,
                               "shape": shape}
            case Domain.float:
                description = {"name": symbol.name, "domain": "int",
                               "min": round(symbol.min), "max": round(symbol.max), "shape": shape}
            case Domain.enum:
                description = {"name": symbol.name, "domain": "int", "min": 1, "max": len(symbol.enum),
                               "shape": shape}
            case Domain.bool:
                description = {"name": symbol.name, "domain": "bool", "shape": shape}
            case _:
                raise ValueError(f"Unsupported domain {symbol.domain!r} for symbol {symbol.name!r}")
        if not symbol.var and Collection.array in symbol.collection:
            # Pin a non-set array parameter to its instance values, like the indicators of a set parameter
            description["fixed"] = True
            description["values"] = Adapter._round_to_int(Adapter._instance_values(symbol, train_data))
        return description

    @staticmethod
    def _instance_values(symbol: MznVar, train_data: pd.DataFrame):
        """
        The value of a parameter in the instance data. All rows of the training data are required to hold the
        same value, since the parameter is described once for the whole instance.
        """
        values = [row[symbol.name] for row in train_data["instance_obj"]]
        if not all(value == values[0] for value in values[1:]):
            raise ValueError(f"Training data rows disagree on the value of parameter {symbol.name!r}")
        return values[0]

    @staticmethod
    def _round_to_int(value):
        """Round a (possibly nested) instance value to an integer, like the bounds of a float symbol."""
        if isinstance(value, list):
            return [Adapter._round_to_int(v) for v in value]
        return round(value)

    @staticmethod
    def _set_members(symbol: MznVar) -> list:
        """
        The members of a set, in the order of its binary indicator variables: for an int set variable, every
        integer from min to max, generalizing the observed members exactly as the MiniZinc declaration does;
        for an enum set, the observed enum members, ordered by their enum value; for a set parameter, the
        observed members, as they are pinned to instance values.
        """
        if symbol.domain == Domain.enum:
            return sorted(symbol.indices[-1], key=lambda e: e.value)
        if symbol.var:
            return list(range(symbol.min, symbol.max + 1))
        return sorted(symbol.indices[-1])

    @staticmethod
    def _set_description(symbol: MznVar, train_data: pd.DataFrame) -> dict:
        """
        Describe a set symbol as binary indicator variables over its members: one indicator per member of every
        element of the set. The indicators have the shape of the set (a single element) extended by the members,
        e.g. an array of n sets becomes indicators of shape (n, len(members)). For a set parameter the indicators
        are fixed to the membership read from the instance data.
        """
        if len(symbol.indices) > 2:
            raise ValueError(f"Set {symbol.name!r} has more than two dimensions; the binary indicator variables "
                             f"cover at most an array of sets")
        is_array = Collection.array in symbol.collection
        members = Adapter._set_members(symbol)
        description = {"name": symbol.name, "domain": "bool", "fixed": not symbol.var,
                       "shape": [max(i) - min(i) + 1 for i in symbol.indices[:-1]] + [len(members)]}
        if not symbol.var:
            # A set parameter's indicators are fixed to its membership in the instance data
            value = Adapter._instance_values(symbol, train_data)
            description["values"] = [[int(e in s) for e in members] for s in value] if is_array \
                else [int(e in value) for e in members]
        return description

    def _run_with_oracle(self, input_name: str, output_name: str, stderr: list[str]):
        """
        Run the pycona entry point in the container and bridge its queries with the oracle.

        The input and the output file names are passed to the entry point as its arguments. The queries and the
        answers travel as JSON lines. The Docker exec stream frames the algorithm's stdout and stderr so that the
        two can be told apart, while the standard input carries the answers as plain bytes. The SocketIO wrapper
        returned by the Docker SDK is read-only and exposes no write access, so the underlying socket is used
        for the input and output of the channel. The stderr frames are collected into the list passed in, so that
        the caller can report the reason the algorithm stopped.
        """
        exec_id = self.docker_client.api.exec_create(
            container=self.container.id,
            cmd=["python", "/app/main.py", f"/app/data/{input_name}", f"/app/data/{output_name}"],
            stdin=True,
            stdout=True,
            stderr=True,
        )["Id"]
        sock = self.docker_client.api.exec_start(exec_id, tty=False, stream=True, socket=True)
        stream = sock._sock

        buffer = b""
        try:
            while True:
                while b"\n" not in buffer:
                    kind, payload = self._read_frame(stream)
                    if kind is None:
                        return  # The algorithm finished without leaving a query pending
                    if kind == 1:
                        buffer += payload
                    elif kind == 2:
                        stderr.append(payload.decode(errors="replace"))
                        logging.debug("GrowAcq stderr: %s", stderr[-1])
                line, buffer = buffer.split(b"\n", 1)
                if not line.strip():
                    continue
                answer = self._answer_query(json.loads(line))
                stream.sendall(json.dumps({"answer": answer}).encode() + b"\n")
        finally:
            sock.close()

    def _answer_query(self, query: dict) -> bool:
        """
        Answer a single query posed by the GrowAcq algorithm. The query is a JSON object with a "type" field
        ("membership", "recommendation", or "generalization") and a payload to be classified, e.g. the current
        assignment for a membership query. Answering it from the reference MP model is not implemented yet.
        """
        raise NotImplementedError("Answering GrowAcq queries from the reference MP model is not implemented yet.")

    def _read_exactly(self, stream, size: int):
        data = b""
        while len(data) < size:
            try:
                chunk = stream.recv(size - len(data))
            except TimeoutError:
                # The algorithm may compute for longer than the socket timeout; keep reading while the container
                # is alive, and fail only once it has stopped
                self.container.reload()
                if self.container.status != "running":
                    raise AdapterException("The GrowAcq container stopped while its output was being read.")
                continue
            if not chunk:
                return None
            data += chunk
        return data

    def _read_frame(self, stream):
        header = self._read_exactly(stream, 8)
        if header is None:
            return None, None
        length = int.from_bytes(header[4:], "big")
        payload = self._read_exactly(stream, length) if length else b""
        return header[0], payload

    def _translate_output(self, symbols: dict[str, MznVar], constraints: str, stderr: str) -> str:
        """
        Produce the final MiniZinc model. The algorithm's stderr is prepended as comments for traceability; the
        symbol declarations come from the symbols; the learned constraints come from the container in the raw
        CPMpy form, with references to set indicators turned back into membership tests and array indices shifted
        from the 0-based CPMpy indexing to the 1-based MiniZinc indexing. The raw output of the algorithm is kept
        as a comment for manual verification of the translation.
        """
        mzn = textwrap.indent(stderr, prefix="% ")
        mzn += "\n% The model learned by GrowAcq, before conversion to MiniZinc:\n"
        mzn += "\n".join("% " + line for line in constraints.splitlines())

        for symbol in symbols.values():
            mzn += f"\n{symbol.to_str(symbols)}"
        # Enum members are not valid MiniZinc tokens, hence they are referred to by name
        set_members = {s.name: [e.name if isinstance(e, Enum) else e for e in self._set_members(s)]
                       for s in symbols.values() if Collection.set in s.collection}
        mzn += "\n" + self._to_minizinc(constraints, set_members)
        return mzn

    @staticmethod
    def _to_minizinc(constraints: str, set_members: dict[str, list]) -> str:
        """
        Convert the learned constraints in the raw CPMpy form to MiniZinc: CPMpy equality becomes MiniZinc
        equality, the parentheses CPMpy wraps around variable references are stripped, references to a set's
        binary indicators become membership tests in the original set, and the array indices are shifted from the
        0-based CPMpy indexing to the 1-based MiniZinc indexing, e.g. `(x[0,1]) != (x[2,3])` becomes
        `constraint x[1,2] != x[3,4];`.
        """
        mzn = ""
        for line in constraints.splitlines():
            if not line.strip():
                continue
            text = line.replace("==", "=")
            text = re.sub(r"\((\w+\[[^\]]*\])\)", r"\1", text)
            text = Adapter._translate_set_refs(text, set_members)
            text = re.sub(r"\[(\d+(?:,\d+)*)\]",
                          lambda m: f"[{', '.join(str(int(i) + 1) for i in m.group(1).split(','))}]", text)
            mzn += f"constraint {text};\n"
        return mzn

    @staticmethod
    def _translate_set_refs(text: str, set_members: dict[str, list]) -> str:
        """
        Replace references to a set's binary indicators with membership tests in the original set: the last index
        of a reference selects the member, and any remaining indices address the element of an array of sets. The
        outer indices are left unshifted so that the subsequent shift to the 1-based MiniZinc indexing applies to
        them, e.g. `hosts[5]` becomes `bool2int(6 in hosts)` and `shifts[1,2]` becomes `bool2int(2 in shifts[1])`.
        """

        def replace(match: re.Match) -> str:
            name, indices = match.group(1), match.group(2)
            if name not in set_members:
                return match.group(0)
            parts = [int(i) for i in indices.split(",")]
            member = set_members[name][parts[-1]]
            outer = ",".join(str(i) for i in parts[:-1])
            return f"bool2int({member} in {name}[{outer}])" if outer else f"bool2int({member} in {name})"

        return re.sub(r"(\w+)\[([\d, ]+)\]", replace, text)

    @override
    def __del__(self):
        logging.info(f"Cleaning up {self.container_tag} docker container...")
        try:
            self.container.stop()
            self.container.remove()
        except docker.errors.NotFound:
            pass
        finally:
            shutil.rmtree(self.local_data_dir, ignore_errors=True)
