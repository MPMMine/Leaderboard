FROM python:3.8-slim

# Install git (required to clone the repository)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

# Set the working directory
WORKDIR /app

# Clone the repository, keeping only the contents of the AAAI2024 directory
RUN git clone --depth 1 https://github.com/MPMMine/Dimosts-ActiveConLearn.git /tmp/repo \
    && mv /tmp/repo/AAAI2024/* /app/ \
    && rm -rf /tmp/repo

# Install the required Python packages.
# cpmpy is pinned to 0.9.21, the newest release compatible with the code. Releases
# >= 0.9.22 change the behavior of sum() over numpy arrays and break the
# acquisition loop in ConAcq.py with a ValueError.
RUN pip install --no-cache-dir numpy scikit-learn ortools "cpmpy==0.9.21"

# Default command (can be overridden at runtime)
CMD ["sleep", "infinity"]