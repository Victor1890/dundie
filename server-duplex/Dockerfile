# The `devel` image has all of this too, but is a 5 GB download. These packages are 1 GB.
FROM nvidia/cuda:13.5.0-base-ubuntu24.04 AS build
RUN --mount=type=tmpfs,target=/var/lib/apt/lists \
    apt-get update && apt-get install -y --no-install-recommends curl ca-certificates pkg-config \
    cuda-nvcc-13-5 cuda-nvrtc-dev-13-5 libcublas-dev-13-5 libcurand-dev-13-5
RUN curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.101.0
# The stubs stand in for the driver library, which only the host has.
ENV PATH="/root/.cargo/bin:$PATH" LIBRARY_PATH=/usr/local/cuda/lib64/stubs
# An image build sees no GPU, so the oldest supported generation is named here: 80 is RTX 30 and newer.
ARG CUDA_COMPUTE_CAP=80
ENV CUDA_COMPUTE_CAP=$CUDA_COMPUTE_CAP
WORKDIR /src
COPY . .
# The cache mounts keep compiled dependencies between builds. They are not in the image, so copy the program out.
RUN --mount=type=cache,target=/root/.cargo/registry --mount=type=cache,target=/src/target \
    cargo build --release --locked --bin server-duplex && cp target/release/server-duplex /server-duplex

FROM ubuntu:24.04
RUN --mount=type=tmpfs,target=/var/lib/apt/lists \
    apt-get update && apt-get install -y --no-install-recommends curl ca-certificates
# Only the CUDA libraries the server links to. The driver's own come from the host.
COPY --from=build /usr/local/cuda/lib64/libcudart.so.13 /usr/local/cuda/lib64/libcublas.so.13 \
    /usr/local/cuda/lib64/libcublasLt.so.13 /usr/local/cuda/lib64/libcurand.so.10 /usr/local/lib/
RUN ldconfig
WORKDIR /app
COPY scripts scripts
COPY --from=build /server-duplex target/release/server-duplex
ENV DUPLEX_HOME=/models
CMD ["scripts/start.sh", "--host", "0.0.0.0"]
