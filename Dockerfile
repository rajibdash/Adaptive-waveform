# Author: Rajib Dash
# CPU image (default):
#   docker build -t adaptive-waveform .
# GPU image, with the CUDA version that matches the host driver:
#   docker build --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu126 -t adaptive-waveform:gpu .
# Run the Python and C++ tests:
#   docker run --rm adaptive-waveform
FROM python:3.12-slim

ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ make cmake \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# PyTorch is large, so it gets its own layer. Keep the version equal to pyproject.toml.
RUN pip install --no-cache-dir torch==2.9.1 --index-url ${TORCH_INDEX}

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[sim,dev]"

COPY configs ./configs
COPY tests ./tests
COPY cpp ./cpp
RUN cmake -S cpp -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build

CMD ["sh", "-c", "pytest && ctest --test-dir build --output-on-failure"]
