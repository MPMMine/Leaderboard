FROM python:3.12-slim

# Install pycona, the CPMpy-based constraint acquisition library providing the GrowAcq algorithm.
# It pulls in CPMpy (with the OR-Tools CP-SAT solver), scikit-learn and networkx.
RUN pip install --no-cache-dir "pycona==0.4.3"

# Set the working directory
WORKDIR /app

# Copy the oracle bridging the CA system with the adapter and the entry point starting the learning process
COPY oracle.py main.py /app/

# Default command (can be overridden at runtime)
CMD ["sleep", "infinity"]