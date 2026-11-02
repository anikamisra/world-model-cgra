# wmcgra-hw: hardware toolchain for world-model-cgra.
# CGRA-ME's C->DFG flow (LLVM 14), its build dependencies, HDL simulation (Verilator, Icarus,
# cocotb), synthesis (Yosys) and Gurobi for CGRA-ME's ILP mappers.
# Built for the host's native architecture: linux/arm64 on Apple Silicon, linux/amd64 on x86 Linux.
# CGRA-ME itself is NOT built here; scripts/setup_cgrame.sh builds it into the artifacts volume.

# ubuntu:24.04 multi-arch index, pinned 2026-11-02.
FROM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852

ARG DEBIAN_FRONTEND=noninteractive
# apt drops privileges to the _apt user by default. Rootless builders with a single UID mapping
# (podman on clusters without /etc/subuid, see scripts/setup_hw.sh) can't switch users and pass
# APT_SANDBOX_USER=root; Docker builds keep the default.
ARG APT_SANDBOX_USER=_apt
RUN apt-get -o APT::Sandbox::User=${APT_SANDBOX_USER} update \
    && apt-get -o APT::Sandbox::User=${APT_SANDBOX_USER} install -y --no-install-recommends \
      build-essential g++-12 gcc-12 cmake ninja-build make pkg-config \
      git rsync patch file curl ca-certificates time bc \
      bison flex \
      clang-14 llvm-14 llvm-14-dev llvm-14-tools libclang-14-dev \
      zlib1g-dev libzstd-dev libtinfo-dev libedit-dev libxml2-dev libffi-dev \
      python3 python3-venv python3-dev \
      verilator iverilog yosys \
    && rm -rf /var/lib/apt/lists/*

# Gurobi (Linux tarball for this architecture). A license is mounted at run time
# (Academic WLS: /opt/gurobi/gurobi.lic); without one only ClusteredMapper works.
ARG GUROBI_VERSION=13.0.3
ARG TARGETARCH
RUN set -eu; \
    case "${TARGETARCH:-$(dpkg --print-architecture)}" in \
      arm64) GRB_PLAT=armlinux64 ;; amd64) GRB_PLAT=linux64 ;; \
      *) echo "unsupported arch"; exit 1 ;; esac; \
    GRB_SHORT=$(echo "${GUROBI_VERSION}" | tr -d .); \
    GRB_MM=$(echo "${GUROBI_VERSION}" | cut -d. -f1,2); \
    curl -fsSL "https://packages.gurobi.com/${GRB_MM}/gurobi${GUROBI_VERSION}_${GRB_PLAT}.tar.gz" \
      | tar --no-same-owner -xz -C /opt; \
    ln -s "/opt/gurobi${GRB_SHORT}" /opt/gurobi-home; \
    ln -s "/opt/gurobi${GRB_SHORT}/${GRB_PLAT}" /opt/gurobi-platform; \
    rm -rf /opt/gurobi-platform/docs /opt/gurobi-platform/examples /opt/gurobi-platform/matlab \
           /opt/gurobi-platform/R; \
    mkdir -p /opt/gurobi

# Python tools for the hardware side (cocotb testbenches, golden model, scripts).
COPY requirements-hw.txt /tmp/requirements-hw.txt
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements-hw.txt

COPY entrypoint.sh /usr/local/bin/wmcgra-entrypoint
RUN chmod 755 /usr/local/bin/wmcgra-entrypoint

ENV PATH=/usr/lib/llvm-14/bin:/opt/venv/bin:/opt/gurobi-platform/bin:$PATH \
    LD_LIBRARY_PATH=/opt/gurobi-platform/lib \
    GRB_LICENSE_FILE=/opt/gurobi/gurobi.lic \
    CC=gcc-12 CXX=g++-12
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/wmcgra-entrypoint"]
CMD ["bash"]
