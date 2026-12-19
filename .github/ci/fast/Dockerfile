FROM debian:trixie-20261020-slim@sha256:62bd423aeee912639ca8ee681c2b762cb3e25137e0a92b20be455898a9f034ad
ARG RECIPE
LABEL org.ps5lm.ci.recipe=$RECIPE
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ccache zstd nodejs git ca-certificates wget curl unzip rsync cmake ninja-build \
    clang-19 llvm-19-dev lld-19 libclang-rt-19-dev libclang-19-dev libclang-cpp19-dev \
    libllvmspirvlib-19-dev libclc-19-dev spirv-tools spirv-headers glslang-tools \
    meson pkgconf flex bison python3 python3-mako python3-yaml python3-packaging python3-setuptools \
    zlib1g-dev libzstd-dev libffi-dev libedit-dev libxml2-dev libvulkan-dev glslc ffmpeg xxd \
    && rm -rf /var/lib/apt/lists/*
ENV PATH=/usr/lib/llvm-19/bin:$PATH
