# syntax=docker/dockerfile:1
#
# TARZAN - Docker image
# =====================
#
# Ubuntu-based image that contains:
#   * the full TARZAN source tree in /TARZAN;
#   * all TARZAN executables (benchmarks, backwards reachability, Timed CLTLoc Games)
#     built exactly as described in /TARZAN/CMakeLists.txt, in /TARZAN/executables;
#   * the TARZAN library installed system-wide (headers, libTARZAN.a, CMake
#     package files) in /usr/local, so that users can write their own C++
#     programs that call the TARZAN API;
#   * a guide to the artifact in /root/README.md (benchmark reproduction and
#     handmade examples, see artifact/ARTIFACT_GUIDE.md);
#   * ready-to-build example programs in /root/tarzan_example_project;
#   * TChecker (default: v0.8) installed in /opt/tchecker, so that the benchmark
#     scripts can compare TARZAN against it.
#
# This Dockerfile must be built with the repository ROOT as build context:
#
#   docker build --platform linux/arm64 -f artifact/Dockerfile -t tarzan:arm64 .
#   docker build --platform linux/amd64 -f artifact/Dockerfile -t tarzan:amd64 .
#
# See artifact/README.md for the full instructions.

ARG UBUNTU_VERSION=26.04
FROM ubuntu:${UBUNTU_VERSION}

LABEL org.opencontainers.image.title="TARZAN" \
      org.opencontainers.image.description="TARZAN: Timed Automata Region and Zone library for real-time systems ANalysis" \
      org.opencontainers.image.source="https://github.com/andreamanini98/TARZAN" \
      org.opencontainers.image.licenses="MIT"

ARG DEBIAN_FRONTEND=noninteractive

# Number of parallel compilation jobs (0 = use all available cores).
# Lower it (e.g., --build-arg BUILD_JOBS=2) if the build runs out of memory.
ARG BUILD_JOBS=0


# -----------------------------------------------------------------------------
# 1. System dependencies.
#    - clang + libomp-dev  : C++20 compiler with OpenMP (mirrors AppleClang + Homebrew libomp on macOS).
#    - libboost-*          : Boost >= 1.90 (headers + filesystem), as required by CMakeLists.txt.
#    - git                 : needed by CMake FetchContent to download Abseil.
#    - time, bc, python3   : needed by the benchmark scripts.
#    - texlive-*           : needed to compile the LaTeX summary of the benchmarks (pdflatex).
#    - graphviz            : needed to render the Strategy Graphs (.dot files).
#    - flex, bison,
#      libboost-json-dev   : needed to build TChecker.
#    - vim, nano, less     : convenience tools for interactive use.
# -----------------------------------------------------------------------------
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        build-essential \
        clang \
        libomp-dev \
        cmake \
        make \
        git \
        ca-certificates \
        libboost-dev \
        libboost-filesystem-dev \
        libboost-json-dev \
        flex \
        bison \
        python3 \
        time \
        bc \
        graphviz \
        texlive-latex-recommended \
        texlive-fonts-recommended \
        texlive-latex-extra \
        vim \
        nano \
        less \
 && rm -rf /var/lib/apt/lists/*


# -----------------------------------------------------------------------------
# 2. Toolchain configuration.
#    CMakeLists.txt links OpenMP through the plain library name "omp" (Homebrew
#    libomp on macOS), so "-lomp" must resolve through the default linker path,
#    both for the TARZAN build and for user projects linking TARZAN::TARZAN.
#    On Ubuntu 26.04 libomp-dev already provides it; on releases where LLVM's
#    libomp only lives in /usr/lib/llvm-<N>/lib this step makes it visible.
# -----------------------------------------------------------------------------
RUN LLVM_LIBDIR="$(dirname "$(readlink -f "$(clang++ -print-file-name=libomp.so)")")" \
 && echo "LLVM libomp directory: ${LLVM_LIBDIR}" \
 && test -f "${LLVM_LIBDIR}/libomp.so" \
 && ln -sf "${LLVM_LIBDIR}"/libomp.so* /usr/local/lib/ \
 && echo "${LLVM_LIBDIR}" > /etc/ld.so.conf.d/llvm-libomp.conf \
 && ldconfig

# Use clang everywhere (TARZAN build and user projects).
ENV CC=clang \
    CXX=clang++


# -----------------------------------------------------------------------------
# 3. TChecker (https://github.com/ticktac-project/tchecker), used by the
#    benchmark scripts as the zone-based tool TARZAN is compared against.
#    - Built before copying TARZAN, so that changes to the TARZAN sources do not
#      trigger a TChecker rebuild.
#    - CMAKE_POLICY_VERSION_MINIMUM is required because TChecker declares
#      cmake_minimum_required(VERSION 2.8.12), which CMake >= 4 refuses.
#    - Compiled with g++: TChecker's Release flags use -flto, which works out of
#      the box with GCC and the system linker.
#    - Only the installed targets are built (tests need Catch2, docs need Doxygen).
#    - Boost >= 1.90 removed the boost::json::error_code alias used by
#      tck-simulate (TChecker v0.8): it is replaced by the type it aliased,
#      boost::system::error_code (no-op on TChecker versions that do not use it).
# -----------------------------------------------------------------------------
ARG TCHECKER_VERSION=v0.8
ARG TCHECKER_REPO=https://github.com/ticktac-project/tchecker.git
ENV TCHECKER_HOME=/opt/tchecker
RUN JOBS="${BUILD_JOBS}"; [ "${JOBS}" -gt 0 ] 2>/dev/null || JOBS="$(nproc)"; \
    git clone --depth 1 --branch "${TCHECKER_VERSION}" "${TCHECKER_REPO}" /tmp/tchecker \
 && sed -i 's/boost::json::error_code/boost::system::error_code/g' /tmp/tchecker/src/tck-simulate/tck-simulate.cc \
 && cmake -S /tmp/tchecker -B /tmp/tchecker/build \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX="${TCHECKER_HOME}" \
        -DCMAKE_CXX_COMPILER=g++ \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
 && cmake --build /tmp/tchecker/build -j "${JOBS}" \
        --target tck-reach tck-liveness tck-simulate tck-syntax libtchecker_static \
 && cmake --install /tmp/tchecker/build \
 && rm -rf /tmp/tchecker \
 && test -x "${TCHECKER_HOME}/bin/tck-reach"

ENV PATH="${TCHECKER_HOME}/bin:${PATH}"


# -----------------------------------------------------------------------------
# 4. TARZAN sources.
# -----------------------------------------------------------------------------
WORKDIR /TARZAN
COPY . /TARZAN

# Remove artifacts that may have been copied from a host build (just in case
# the .dockerignore file was not honoured) and make scripts executable.
RUN rm -rf /TARZAN/build /TARZAN/executables /TARZAN/output /TARZAN/cmake-build-* \
 && find /TARZAN -name "*.sh" -exec chmod +x {} +


# -----------------------------------------------------------------------------
# 5. Build TARZAN as described in CMakeLists.txt.
#    This creates the static library and ALL executables:
#      /TARZAN/executables/executableFile
#      /TARZAN/executables/benchmark_executables/*
#      /TARZAN/executables/backwards_executables/*
#      /TARZAN/executables/games_executables/{production_cell,med_app}/*
# -----------------------------------------------------------------------------
RUN JOBS="${BUILD_JOBS}"; [ "${JOBS}" -gt 0 ] 2>/dev/null || JOBS="$(nproc)"; \
    cmake -S /TARZAN -B /TARZAN/build -DCMAKE_BUILD_TYPE=Release \
 && cmake --build /TARZAN/build -j "${JOBS}"


# -----------------------------------------------------------------------------
# 6. Install TARZAN system-wide (equivalent to install_library.sh).
#    Installed files:
#      /usr/local/include/TARZAN/...   headers
#      /usr/local/lib/libTARZAN.a      library archive
#      /usr/local/lib/cmake/TARZAN/    CMake package files (find_package(TARZAN))
#    Abseil (fetched by CMake) is installed in /usr/local as well, since TARZAN
#    headers and the exported CMake targets depend on it.
# -----------------------------------------------------------------------------
RUN cmake --install /TARZAN/build \
 && ldconfig


# -----------------------------------------------------------------------------
# 7. Example programs + smoke test of the installed library.
#    The three examples are built against the installed library and run; the
#    image build fails if any of them does not give the expected answer.
# -----------------------------------------------------------------------------
COPY artifact/example_project /root/tarzan_example_project
RUN cmake -S /root/tarzan_example_project -B /tmp/tarzan_example_build \
 && cmake --build /tmp/tarzan_example_build -j \
 && cd /root/tarzan_example_project \
 && /tmp/tarzan_example_build/ta_reachability models/ta/coffee_machine.txt Goal \
      | tee /dev/stderr | grep "Goal is reachable" > /dev/null \
 && /tmp/tarzan_example_build/network_reachability models/network/train_gate train.in gate.up \
      | tee /dev/stderr | grep "Goal is not reachable" > /dev/null \
 && /tmp/tarzan_example_build/timed_game models/game/arena.txt models/game/winning_condition.txt /tmp/strategy.dot \
      | tee /dev/stderr | grep "CONTROLLER wins" > /dev/null \
 && test -s /tmp/strategy.dot \
 && rm -rf /tmp/tarzan_example_build /tmp/strategy.dot

# Guide to the artifact (benchmark reproduction + handmade examples).
COPY artifact/ARTIFACT_GUIDE.md /root/README.md


# -----------------------------------------------------------------------------
# 8. Interactive environment.
# -----------------------------------------------------------------------------
COPY artifact/welcome.sh /etc/profile.d/tarzan_welcome.sh
RUN chmod +x /etc/profile.d/tarzan_welcome.sh \
 && echo '[ -n "$PS1" ] && . /etc/profile.d/tarzan_welcome.sh' >> /root/.bashrc

ENV TARZAN_HOME=/TARZAN

# Start in /root, next to README.md and the example programs.
WORKDIR /root
CMD ["/bin/bash"]
