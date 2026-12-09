# === Stage 1: Build Stage ===
FROM gcc:12-bookworm AS build

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN git clone --depth 1 https://github.com/MPMMine/Dimosts-QuAcq2.git .
# Make the benchmark path relative (drop the leading '/') so it resolves to ./benchmarks/ next to the executable
RUN sed -i 's|string path = "/benchmarks/";|string path = "benchmarks/";|' main.cpp
RUN bash compile.sh

# === Stage 2: Runtime Stage ===
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /app/run .
COPY --from=build /app/benchmarks ./benchmarks

CMD ["sleep", "infinity"]