import dataclasses
import logging
import re
import shutil
import uuid
import json
from enum import Enum
from typing import override, Any
from pathlib import Path
import tempfile
import textwrap
import math

import docker
import pandas as pd

from mpmmine.evaluator.adapter import AbstractAdapter, AdapterException, MznVar, Domain, Collection
from mpmmine.evaluator.configuration import Configuration

# Required disclaimer
# Some parts of the adapter were written with the partial help of an AI model
# Such parts of the code are appropriately marked


class Adapter(AbstractAdapter):
    container: docker.models.containers.Container

    COMPARISONS = {
        "==": "=",
        "!=": "!=",
        "<": "<",
        "<=": "<=",
        ">": ">",
        ">=": ">="
    }

    @override
    def __init__(self, configuration: Configuration):
        super().__init__(configuration)
        logging.info(f"Starting {self.container_tag} docker container...")
        self.local_data_dir = Path(tempfile.mkdtemp(prefix="mpmmine_data_", suffix="_COUNTCP"))
        self._owns_local_data_dir = True
        self.local_data_dir.chmod(0o777)
        self.container = self.docker_client.containers.run(
            image=self.image_tag,
            name=self.container_tag,
            detach=True,
            volumes ={str(self.local_data_dir.resolve()): {'bind': '/app/mpmmine-data', 'mode': 'rw'}}
        )

#=== Helper functions for input file creation ===
    @staticmethod
    def prepare_json_values(value, enum_map=None):
        '''
            Prepares values in a format expected by input json file.
            - enum values are converted to their corresponding index values indicated by mapping
            - set and range are converted to lists, sets are also then sorted according to the mapping order if are enum sets
            - dict and list values recursively process children values
            - int, float, bool, str and None values are returned as is
        '''
        if isinstance(value, Enum):
            if enum_map is None or value.name not in enum_map:
                raise AdapterException(f"Unknown enum value: {value.name}")
            return enum_map[value.name]

        if isinstance(value, dict):
            converted = {}
            for name, child_value in value.items():
                converted[name] = Adapter.prepare_json_values(child_value, enum_map)
            return converted

        if isinstance(value, set):
            value = list(value)
            if enum_map is not None:  # if its an enum set, follow the mapped order from mznvar
                value.sort(key=lambda member: enum_map[member.name])

        if isinstance(value, range):
            value = list(value)

        if isinstance(value, list):
            converted = []
            for child_value in value:
                converted.append(Adapter.prepare_json_values(child_value, enum_map))
            return converted

        if isinstance(value, (int, float, bool, str)) or value is None:
            return value

        raise AdapterException(f"[COUNT-CP] - Unsupported parameter type: {type(value)}")

    @staticmethod
    def encode_set_membership(value, possible_members):
        '''
            Helper function for prepare_json_solutions.

            Given the actual members and possible members / domain of set, the function creates a membership
            bit mapping for given value. The function also works recursively for lists of sets.

            Ex. value = {1,2,4,5} and possible_members = [1,2,3,4,5], result would be [1,1,0,1,1]
        '''
        if isinstance(value, list):
            converted = []
            for child in value:
                converted.append(Adapter.encode_set_membership(child, possible_members))
            return converted

        if isinstance(value, (set, range)):
            if possible_members and isinstance(possible_members[0], Enum):
                present = {member.name for member in value}  # compare names not Python objects in case of different types
                possible = {member.name for member in possible_members}
                if not present.issubset(possible):
                    raise AdapterException(f"Set contains undeclared enum members: {present - possible}")
                return [int(member.name in present) for member in possible_members]

            bits = []
            for member in possible_members:
                bits.append(int(member in value))
            return bits

        raise AdapterException(f"Expected set value, got {type(value)}")

    @staticmethod
    def prepare_json_solutions(solutions, set_domains, enum_maps):
        '''
            Prepares feasible solutions for COUNT-CP.
            - converts sets into a membership bit mapping
            - recursively processess enum children values and converts them to their corresponding index values in original declaration
            - returns any other value as it is

            The result is a list of dictionaries representing each solution in a format expected by input json file.
        '''
        prepared_solutions = []

        for solution in solutions:
            prepared_solution = {}
            for name, value in solution.items():
                if name in set_domains:
                    prepared_solution[name] = Adapter.encode_set_membership(value, set_domains[name])
                elif name in enum_maps:
                    prepared_solution[name] = Adapter.prepare_json_values(value, enum_maps.get(name))
                else:
                    prepared_solution[name] = value

            prepared_solutions.append(prepared_solution)

        return prepared_solutions


# The function below was implemented with the partial help of an AI model
    @staticmethod
    def get_array_shape(value, var_name, example_number):
        '''
            Returns the shape of one encoded decision variable. All elements at the same level must have the same shape.
            For example, [[1, 2, 3], [4, 5, 6]] has shape (2, 3). Scalar is considered of no shape ().
        '''
        if not isinstance(value, list):
            return ()

        if not value:
            return (0,)

        first_child_shape = Adapter.get_array_shape(value[0], var_name, example_number)
        for child in value[1:]:  # safety check whether all child nodes are of equal length
            child_shape = Adapter.get_array_shape(child, var_name, example_number)
            if child_shape != first_child_shape:
                raise AdapterException(f"[COUNT-CP] training example {example_number}: irregular array for {var_name}. Expected element shape {first_child_shape}, got {child_shape}.")
        return (len(value),) + first_child_shape

    @staticmethod
    def make_format_template(value, low, high):
        '''
            Creates the formatTemplate entry for one decision variable. The structure of the first solution determines the shape of the template.
            It is assumed the domain of each value to be the same, which is the domain of the whole decision variable
            For example, [2, 5] with domain 1..8 becomes [{"low": 1, "high": 8}, {"low": 1, "high": 8}].
        '''
        if isinstance(value, list):
            return [Adapter.make_format_template(member, low, high) for member in value]

        return {"low": low, "high": high}

#=== input file creation and formatting ===

# The function below was implemented with the partial help of an AI model
    def prepare_training_data(self, train_data: pd.DataFrame, symbols: dict[str, MznVar], fold: int) -> dict:
        '''
            Prepares the input for one COUNT-CP training fold in a form of a json dict.
            - Keeps only feasible solutions
            - Checks whether all examples belong to the same instance, are supported by count-cp and have the same shape
            - Maps the enum values to their declaration in domain (eg. subset of CITY={Bristol, Brighton, London} like lived_in=[London, Bristol], is mapped to [3,1])
            - Converts decision variable sets to membership bits
            - Builds each element of a json input file expected by Count-CP such in expected format
                - inputData with parameter values
                - formatTemplate with domains of each variable
                - solutions with feasible values of decision variables
                - nonSolutions and tests fields remain unused and empty since adapter trains on feasible data and evaluation is handled separately
        '''

        if train_data.empty:
            raise AdapterException("Empty training data")

        instance_parameter_values = train_data["instance_obj"] #check whether all parameters are the same across all instances
        first_instance_parameters = instance_parameter_values.iloc[0]
        for parameter_value in instance_parameter_values:
            if parameter_value != first_instance_parameters:
                raise AdapterException("COUNT-CP cannot train on examples from multiple parameter instances in one run.")

        for symbol in symbols.values(): #count-cp cant process more than 2-dimensional solution variables, nor float values
            if symbol.var:
                if len(symbol.collection) > 2:
                    raise AdapterException(f"Count-CP cannot train on solutions with more than two dimensions - {symbol.name}, with {len(symbol.collection)} dimensions")

                if symbol.domain == Domain.float:
                    raise AdapterException(f"COUNT-CP does not support floating point decision variables {symbol.name}")

        solutions = [] #count-cp can only be trained on feasible examples
        for _, row in train_data.iterrows():
            if row["actual_class"]:
                solutions.append(row["example_obj"])
        if not solutions:
            raise AdapterException("Provided dataset contains only non-feasible examples. COUNT-CP can be trained on feasible examples only.")

        expected_variable_names = set(solutions[0]) #check whether every solution has the same variables
        for solution in solutions:
            if set(solution) != expected_variable_names:
                raise AdapterException(f"[COUNT-CP] Example solutions have different variables: {expected_variable_names}, {set(solution)}")

        # a solution may contain only a subset of enum members
        # full declaration is used to keep their index numbers consistent across solutions
        enum_maps = {}
        for name, symbol in symbols.items():
            if symbol.domain == Domain.enum:
                declaration = Adapter.enum_domain_declaration(symbol.enum, symbols) #name or parameter declaring the enum values
                enum_maps[name] = {member.name: number for number, member in enumerate(declaration.enum, start=1)}

        # ============== parameters ==============

        json_parameters = {}
        for name, value in first_instance_parameters.items():
            json_parameters[name] = Adapter.prepare_json_values(value, enum_maps.get(name))

        # ============== solutions ==============
        # Store the allowed members in the order used by the membership bits
        set_domains = {}
        for name in solutions[0]:
            symbol = symbols[name]
            if symbol.var and symbol.collection and symbol.collection[-1] == Collection.set:
                if symbol.domain == Domain.enum:
                    declaration = Adapter.enum_domain_declaration(symbol.enum, symbols)
                    set_domains[name] = list(declaration.enum)
                else:
                    set_domains[name] = range(min(symbol.indices[-1]), max(symbol.indices[-1]) + 1)

        json_solutions = Adapter.prepare_json_solutions(solutions, set_domains, enum_maps)

        reference_shapes = {} #safety precausion - check whether all solutions have the same shape, all encoded examples must fit the same formatTemplate
        for name, value in json_solutions[0].items():
            reference_shapes[name] = Adapter.get_array_shape(value, name, 1)

        for example_number, solution in enumerate(json_solutions[1:], start=2):
            for name, value in solution.items():
                expected_shape = reference_shapes[name]
                actual_shape = Adapter.get_array_shape(value, name, example_number)
                if actual_shape != expected_shape:
                    raise AdapterException(f"[COUNT-CP] Training example {example_number}:  expected shape {expected_shape} for {name}, got {actual_shape}.")


        # ============== formatTempalte ==============

        formatTemplate = {}

        for name, values in json_solutions[0].items():
            if name in set_domains: #sets are encoded as membership bits thus 0/1
                formatTemplate[name] = Adapter.make_format_template(values, 0, 1)
            elif name in enum_maps: #for enum returns the range of enum values
                formatTemplate[name] = Adapter.make_format_template(values, 1, len(enum_maps[name]))
            else: #for other type of values returns min and max values of the whole decision variable from training
                formatTemplate[name] = Adapter.make_format_template(values, symbols[name].min, symbols[name].max)

        json_data = {
            "inputData": json_parameters,
            "formatTemplate": formatTemplate,
            "solutions": json_solutions,
            "nonSolutions": [],
            "tests": [],
        }

        return json_data


    @override
    def run(self, train_data: pd.DataFrame, symbols: dict[str, MznVar], fold_id: int) -> str:
        unique_run_id = uuid.uuid4().hex[:8]
        prepared_training_data = self.prepare_training_data(train_data, symbols, fold_id)
        input_training_file = self.local_data_dir / f"fold_{fold_id}_run_{unique_run_id}.json"
        container_input_path = f"/app/mpmmine-data/{input_training_file.name}"

        cmd_list = [
            "timeout", "--kill-after=2s", str(self.configuration.run_timeout),
            "python", "-u", "/app/learn_model.py", container_input_path,
        ]

        logging.info("Running COUNT-CP fold %s with a %s-second time limit", fold_id, self.configuration.run_timeout)
        try:
            with input_training_file.open("w", encoding="utf-8") as file:
                json.dump(prepared_training_data, file)
            result = self.container.exec_run(cmd=cmd_list, workdir="/app")
        finally: #remove the local json input file
            try:
                input_training_file.unlink(missing_ok=True)
            except OSError as error:
                logging.warning("Could not remove COUNT-CP input file %s: %s", input_training_file, error)

        output = result.output.decode("utf-8", errors="replace")
        if result.exit_code == 124:
            raise AdapterException(f"COUNT-CP timed out after {self.configuration.run_timeout} seconds.\n{output}")
        if result.exit_code != 0:
            raise AdapterException(f"COUNT-CP failed with exit code {result.exit_code}:\n{output}")

        marker = "=== COUNT-CP JSON ===" #learn_model.py places such marker before json output
        learner_log, separator, constraints_json = output.rpartition(marker)
        if not separator:
            raise AdapterException(f"COUNT-CP did not return its constraints:\n{output}")
        try:
            countcp_output = json.loads(constraints_json.strip())
        except json.JSONDecodeError as error:
            raise AdapterException(f"Invalid COUNT-CP result:\n{output}") from error
        logging.debug("COUNT-CP output before JSON:\n%s", learner_log)
        model = self.translate_to_minizinc(countcp_output, symbols)
        comment_lines = ["% Raw COUNT-CP output"]

        for line in output.splitlines():
            comment_lines.append(f"% {line}")

        return "\n".join(comment_lines) + "\n\n" + model

    @override
    def __del__(self):
        container = getattr(self, "container", None)
        try:
            if container is not None:
                logging.info(f"Cleaning up {self.container_tag} docker container...")
                try:
                    self.container.stop()
                    self.container.remove()
                except docker.errors.NotFound:
                    pass
        finally:
            data_dir = getattr(self, "local_data_dir", None)
            if data_dir is not None and getattr(self, "_owns_local_data_dir", False):
                shutil.rmtree(data_dir, ignore_errors=True)

    #===================== Translator

    @staticmethod
    def enum_domain_declaration(enum_type, symbols: dict[str, MznVar]) -> MznVar:
        '''
            Searches for and returns a MznVar symbol that declares possible enum values of an enum variable.
            Iterates through all the symbols, looking for the first parameter that the given enum is a subset of.
            Eg. for an enum names = {"Bristol", "London"}, returns a parameter CITY = {Bristol, Brighton, London}
        '''
        names = {member.name for member in enum_type}

        for symbol in symbols.values():
            is_parameter = not symbol.var
            is_enum = symbol.domain == Domain.enum
            is_set = symbol.collection == [Collection.set]
            if (is_parameter and is_enum and is_set and names.issubset(member.name for member in symbol.enum)):
                return symbol
        raise AdapterException(f"COUNT-CP cannot find an enum declaration for {sorted(names)}")

    @staticmethod
    def get_domain_enum_indexes(indices, symbols: dict[str, MznVar]) -> tuple[str, list[int]]:
        '''
            Returns the enum type name and the indexes from enum-domain of an array axis (arrays indexed by enum values).
            For CITY = {Bristol, Brighton, London}, an axis containing Brighton and London gives ("CITY", [2, 3]) - in the order of the CITY declaration
        '''
        first = next(iter(indices))
        declaration = Adapter.enum_domain_declaration(type(first), symbols)
        names = {member.name for member in indices}
        domain_indexes = []
        for number, member in enumerate(declaration.enum, start=1):
            if member.name in names:
                domain_indexes.append(number)
        return declaration.name, domain_indexes


# The function below was implemented with the partial help of an AI model
    @staticmethod
    def minizinc_declaration(symbol: MznVar, symbols: dict[str, MznVar]) -> str:
        '''
            Creates a MiniZinc declaration for a parameter or decision variable.
            Most declarations can be created directly using MznVar.to_str(). Enum values and arrays indexed by enums need additional handling.

            For enum values, the function finds the original enum declaration and uses its name, for example 'var CITY: selected;'.

            For arrays indexed by enums, the element declaration is created separately from the array indices. Numeric indices use their original
            range, while enum indices are restored using to_enum(). For example, an array indexed by Brighton and London from
            CITY = {Bristol, Brighton, London} is declared as: array[{to_enum(CITY, 2), to_enum(CITY, 3)}] of var 0..10: load;
        '''
        enum_set = symbol.domain == Domain.enum and Collection.set in symbol.collection
        enum_declaration = enum_set and not symbol.var and symbol.collection == [Collection.set]
        enum_indices = False
        for collection_kind, indices in zip(symbol.collection, symbol.indices):
            if collection_kind == Collection.array:
                if any(isinstance(index, Enum) for index in indices):
                    enum_indices = True
                    break

        if not enum_indices and (symbol.domain != Domain.enum or enum_declaration): #non-enum indices and [non-enum or enum-set parameter]
            return symbol.to_str(symbols)

        if symbol.domain == Domain.enum: #either enum variable (array/set/single-value) or single-value enum parameter
            declaration = Adapter.enum_domain_declaration(symbol.enum, symbols) #returns the whole symbol of a domain parameter
            var_prefix = "var " if symbol.var else ""
            set_prefix = "set of " if enum_set else ""
            partial_declaration = f"{var_prefix}{set_prefix}{declaration.name}: {symbol.name};"
        else: #an array indexed by enums, dataclasses.replace creates a copy removing array axes and indices
            no_array = dataclasses.replace(symbol, collection=[c for c in symbol.collection if c != Collection.array], indices=[i for c, i in zip(symbol.collection, symbol.indices) if c != Collection.array])
            partial_declaration = no_array.to_str(symbols)

        dimensions = [] #add array[dimensions] in declaration if array
        for collection_kind, indices in zip(symbol.collection, symbol.indices):
            if collection_kind != Collection.array:
                continue
            if any(isinstance(i, Enum) for i in indices):
                enum_name, domain_indexes = Adapter.get_domain_enum_indexes(indices, symbols)
                index_values = [f"to_enum({enum_name}, {domain_index})" for domain_index in domain_indexes]
                dimensions.append("{" + ", ".join(index_values) + "}")
            else:
                dimensions.append(f"{min(indices)}..{max(indices)}")
        if dimensions:
            return f"array[{', '.join(dimensions)}] of {partial_declaration}"
        return partial_declaration

# Required disclaimer
# The function below was written with the partial help of an AI model
    def translate_single_var(self, variable: str, symbols: dict[str, MznVar]) -> str:
        '''
            Translates the name from a variable leaf into MiniZinc. For example {"variable": "p-0-1"} passes "p-0-1" to this function
            It splits the variable name and its positions, for example "p-0-1" into "p" and "0-1".

            - if the suffix is empty, it is a scalar value. The function returns its name, or enum2int(name) if its value is an enum

            - If there is a suffix, it is split into separate positions and the function looks up the symbol to see what each suffix position refers to according to symbol's collection
                - For an array with numeric indices, adds the position to the first index of that axis and checks whether the result is in range.
                    For example, if x has indices 4..6, x-0 becomes x[4], x-1 x[5] etc.

                - For an array  with enum indices, get_domain_enum_indexes is used to find the enum type and the numbers of the members on that axis.
                    For example, for CITY={Bristol, Brighton, London} if the indices are [Brighton, London], their numbers in the full CITY type are 2 and 3.
                    Position 0 selects Brighton, so load-0 becomes load[to_enum(CITY, 2)].

                - For a set of numbers, the final position selects which member to check.
                  For example, if hosts can contain 4, 5 and 6, hosts-1 selects 5. The result is bool2int(5 in hosts).

                - For a set of enums, the same full enum order that was used to build the membership bits is used.
                    If CITY={Bristol, Brighton, London}, then hosts-1 selects Brighton and gives bool2int(to_enum(CITY, 2) in hosts).

                The function collects array indices in 'mzn_indices' list and keeps the selected set member in set_member.
                For an array of sets, the array indices first select a set. For example, groups-0-1 can become bool2int(5 in groups[1]).

                When there is no set member to check, return the array reference. If the array element stores an enum value, wrap the reference in
                enum2int(), for example enum2int(loc[2]), to recover the number used by COUNT-CP.
        '''
        name, _, suffix = variable.partition("-")

        if name not in symbols:
            raise AdapterException(f"[COUNT-CP] Unknown variable in COUNT-CP output: {variable}")

        symbol = symbols[name]

        if not suffix:
            if not symbol.collection:
                return f"enum2int({name})" if symbol.domain == Domain.enum else name
            raise AdapterException(f"[COUNT-CP] Missing indices for collection variable: {variable}")

        if not symbol.collection:
            raise AdapterException(f"[COUNT-CP] Unexpected indices for scalar variable: {variable}")

        positions = suffix.split("-")
        if len(positions) != len(symbol.collection) or len(positions) != len(symbol.indices):
            raise AdapterException(f"[COUNT-CP] Wrong number of indices: {variable}")

        mzn_indices = []
        set_member = None
        for i in range(len(positions)):
            if not positions[i].isdigit():
                raise AdapterException(f"[COUNT-CP] Invalid index: {variable}")

            position = int(positions[i])
            if symbol.collection[i] == Collection.set and symbol.domain == Domain.enum:
                declaration = Adapter.enum_domain_declaration(symbol.enum, symbols)
                if position >= len(declaration.enum):
                    raise AdapterException(f"[COUNT-CP] Index outside its range: {variable}")
                set_member = f"to_enum({declaration.name}, {position + 1})"
                continue
            if (symbol.collection[i] == Collection.array and any(isinstance(index, Enum) for index in symbol.indices[i])):
                enum_name, domain_indexes = Adapter.get_domain_enum_indexes(symbol.indices[i], symbols)
                if position >= len(domain_indexes):
                    raise AdapterException(f"[COUNT-CP] Index outside its range: {variable}")
                domain_index = domain_indexes[position]
                mzn_indices.append(f"to_enum({enum_name}, {domain_index})")
                continue
            first_index = min(symbol.indices[i])
            last_index = max(symbol.indices[i])
            mzn_index = first_index + position

            if mzn_index > last_index:
                raise AdapterException(f"[COUNT-CP] Index outside its range: {variable}")

            if symbol.collection[i] == Collection.array:
                mzn_indices.append(str(mzn_index))
            elif symbol.collection[i] == Collection.set and i == len(positions) - 1:
                set_member = mzn_index
            else:
                raise AdapterException(f"[COUNT-CP] Unsupported collection structure: {name}")

        if set_member is not None:
            set_name = name
            if mzn_indices:
                set_name += f"[{', '.join(mzn_indices)}]"
            return f"bool2int({set_member} in {set_name})"

        reference = f"{name}[{', '.join(mzn_indices)}]"
        return f"enum2int({reference})" if symbol.domain == Domain.enum else reference

    def translate_expression(self, expression: object, symbols: dict[str, MznVar]) -> str:
        '''
            Translates a single node of the serialized CPMpy constraint tree into MiniZinc.

            The function checks whether the given expression has only the expected fields - either number, boolean, variable for leaves, or
            both operator and args in a single tree node. Examplary part of serialized CPMpy output:
                    {
                        "operator": "=="
                        "args": [{"variable": "hosts-2"}, {"number": 1}]
                    },

            Each node is processed differently:
            - number and bool leaves are returned as strings with type protection
            - in variable leaves name of the variable is expected in a string format and processed through translate_single_var function returning translated leaf string

            For an operator this function is called recursively for each argument. Each call returns a string representing either a single value or another nested expression.
            Those strings are then combined using one of supported operators.

            For example, the sum node in sum([x, y]) <= 7 first produces "sum([x, y])". The comparison node then combines that result with "7".
        '''
        if not isinstance(expression, dict):
            raise AdapterException(f"Expected an expression object, got {expression!r}")
        fields = set(expression) #verify tree structure
        if fields not in ({"number"}, {"boolean"}, {"variable"}, {"operator", "args"}):
            raise AdapterException(f"Invalid expression fields: {sorted(fields)!r}")

        if "number" in expression:
            value = expression["number"]
            if not isinstance(value, int | float) or isinstance(value, bool): #check for bool since True/False passess as an int in isinstance in Python
                raise AdapterException(f"Expected a numeric value, got {value!r}")
            if isinstance(value, float) and not math.isfinite(value): #reject non-finite constants
                raise AdapterException(f"Expected a finite value, got {value!r}")
            return str(value)

        if "boolean" in expression:
            value = expression["boolean"]
            if not isinstance(value, bool):
                raise AdapterException(f"Expected a boolean value, got {value!r} of type {type(value)}")
            return "true" if value else "false"

        if "variable" in expression:
            value = expression["variable"]
            if not isinstance(value, str):
                raise AdapterException(f"Expected a variable name, got {value!r}")
            return self.translate_single_var(value, symbols)

        operator = expression["operator"]
        arguments = expression["args"]
        if not isinstance(operator, str):
            raise AdapterException(f"Expected an operator name, got {operator!r}")
        if not isinstance(arguments, list):
            raise AdapterException(f"Expected an argument list, got {arguments!r}")

        translated_args = [self.translate_expression(argument, symbols) for argument in arguments]
        if operator in self.COMPARISONS and len(translated_args) == 2:
            return f"({translated_args[0]} {self.COMPARISONS[operator]} {translated_args[1]})"
        if operator == "sum":
            return f"sum([{', '.join(translated_args)}])"
        if operator == "-" and len(translated_args) == 1:
            return f"(-({translated_args[0]}))"
        if operator == "-" and len(translated_args) == 2:
            return f"({translated_args[0]} - {translated_args[1]})"
        if operator == "abs" and len(translated_args) == 1:
            return f"abs({translated_args[0]})"

        raise AdapterException(f"[COUNT-CP] Unsupported CPMpy operator: {operator!r}")

    def translate_to_minizinc(self, countcp_output: object, symbols: dict[str, MznVar]) -> str:
        '''
            Builds the full MiniZinc model from the COUNT-CP output. The symbols extracted from the training data are used to declare
            parameters and decision variables. An example of the serialized constraint can be found in src/learn_model.py.

            The function first checks whether the format is as expected, then iterates through symbols to create MiniZinc declarations for
            variables and parameters. Then it iterates through the count-cp output containing learned constraints calling the translate_expression
            function and translating them. Finally it appends solve satisfy; at the end and joins the lines into one string.
        '''

        if not isinstance(countcp_output, dict):
            raise AdapterException("[COUNT-CP] Expected a JSON object in algorithm output.")

        constraints = countcp_output.get("constraints")
        if not isinstance(constraints, list):
            raise AdapterException("[COUNT-CP] Missing constraint list in algorithm output.")

        lines = []
        for symbol in symbols.values():
            lines.append(Adapter.minizinc_declaration(symbol, symbols))

        for constraint in constraints:
            translated = self.translate_expression(constraint, symbols)
            lines.append(f"constraint {translated};")

        lines.append("solve satisfy;")
        return "\n".join(lines) + "\n"
