#!/bin/bash

mkdir -p build

cd build

cmake ..

# Build only the TARZAN library target (skip executables).
cmake --build . --target TARZAN -j

# Build the complete Abseil library.
# CMakeLists.txt does not use an Abseil already installed on the system (e.g., by Homebrew):
# it downloads its own copy (FetchContent, version pinned in CMakeLists.txt) and installs it
# together with TARZAN, so that programs linking libTARZAN.a use the same Abseil version it
# was compiled with. The step above builds only the Abseil libraries TARZAN uses, but the
# install step below copies all of them, and fails if any is missing, e.g.:
#   file INSTALL cannot find ".../output/TARZAN/lib/libabsl_scoped_set_env.a"
# This happens on a fresh clone; on a machine where the full project was already built, the
# libraries already exist in output/TARZAN/lib and this step finishes immediately.
cmake --build _deps/abseil-cpp-build -j

cmake --install .

# Remember to run this shell script with sudo permissions.

# Library will be located at:
# /usr/local/include/TARZAN        - This contains the headers.
# /usr/local/lib/cmake/TARZAN      - This contains cmake files.
# /usr/local/lib/libTARZAN.a       - This is the library archive.

# You can install the library in a custom directory by specifying the installation path as follows:
# cmake --install . --prefix=/path/to/custom/install
