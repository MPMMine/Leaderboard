FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN git clone https://github.com/MPMMine/ML-KULeuven-COUNT-CP .

# A scalar has one element, so binary expressions must skip partitions without pairs.
# This changes learn.py only inside the image; the source repository stays untouched.
#The following patch was prepared with the use of an AI model
RUN python -c "from pathlib import Path; p=Path('/app/learn.py'); s=p.read_text(encoding='utf-8'); old='    all_sequences = gen_sequences(expression.arity)\n'; new=old+'    if expression.arity == 2:\n        all_partitions = [partition for partition in all_partitions if all(len(group) >= 2 for instance in instances if instance.has_solutions() for group in partition.generate_partition_indices(instance))]\n'; assert s.count(old) == 1, 'COUNT-CP scalar patch no longer matches learn.py'; p.write_text(s.replace(old, new), encoding='utf-8')"
RUN python -c "from pathlib import Path; assert 'if expression.arity == 2:' in Path('/app/learn.py').read_text(encoding='utf-8')"

RUN python -m pip install --no-cache-dir cpmpy sympy numpy

RUN python -c "from learn import learn, create_model; from instance import Instance"

COPY src/learn_model.py /app/learn_model.py

CMD ["sleep", "infinity"]
