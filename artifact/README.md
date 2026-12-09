# TARZAN Docker image

This directory contains everything needed to build a Docker image that provides a
ready-to-use **Ubuntu 26.04 LTS** environment with **TARZAN** already built and installed.

The image is meant for interactive use. When a container starts, the user gets a
`bash` shell in which:

* all TARZAN executables (benchmarks, backwards reachability, Timed CLTLoc Games) are already
  built exactly as described in the repository `CMakeLists.txt`. You can run the predefined
  benchmarks right away;
* the TARZAN library is **installed system-wide**, so you can write your own models
  (Liana DSL `.txt` files) and your own C++ programs that call the TARZAN API, and build
  them with `find_package(TARZAN)`;
* **TChecker** (v0.8, the version listed in the TARZAN README) is installed in `/opt/tchecker`
  and is on the `PATH`, so the benchmark scripts can compare TARZAN against it
  ([Section 5.2](#52-forward-reachability-benchmarks));
* a **guide for the users of the artifact** is available at `/root/README.md`. It explains,
  step by step, how to reproduce the benchmarks and how to write and solve handmade models.
  Its source is `artifact/ARTIFACT_GUIDE.md`.

The same Dockerfile builds images for both **arm64** (Apple Silicon, ARM servers) and
**amd64/x86_64** (Intel/AMD machines). The two images have identical contents.

### TL;DR

**Using the published images.** The images are published on Zenodo:
<https://doi.org/10.5281/zenodo.24786313>. Download the tarball that matches your CPU,
together with its `.sha256` file, then:

```bash
# Apple Silicon / ARM machines
shasum -a 256 -c tarzan_latest_arm64.tar.gz.sha256      # optional integrity check
docker load -i tarzan_latest_arm64.tar.gz               # -> Loaded image: tarzan:latest-arm64
docker run -it --name tarzan tarzan:latest-arm64

# Intel / AMD machines
shasum -a 256 -c tarzan_latest_amd64.tar.gz.sha256      # optional integrity check
docker load -i tarzan_latest_amd64.tar.gz               # -> Loaded image: tarzan:latest-amd64
docker run -it --name tarzan tarzan:latest-amd64
```

Inside the container, read the guide with `less /root/README.md`.
Full instructions: [Section 3.2](#32-load-on-the-users-machine) and [Section 4](#4-running-the-container).

**Building the images from source.** From the repository root:

```bash
./artifact/build_images.sh                    # builds tarzan:latest-arm64 and tarzan:latest-amd64
                                              # and exports them to artifact/images/*.tar.gz
docker run -it --name tarzan tarzan:latest-arm64     # (or tarzan:latest-amd64 on Intel/AMD)
```

---

## Contents of this directory

The following table refers to the `artifact` directory structure in the TARZAN repository.

| File | Purpose |
|------|---------|
| `Dockerfile` | Recipe for the image. Build it with the **repository root** as build context. |
| `Dockerfile.dockerignore` | Keeps host build outputs (`cmake-build-*`, `executables`, `output`, `.git`, ...) out of the image. BuildKit uses it automatically. |
| `build_images.sh` | Helper that builds the arm64 and amd64 images and exports them as `.tar.gz` files. |
| `ARTIFACT_GUIDE.md` | Guide for the users of the image (benchmark reproduction + handmade examples). It is copied into the image as `/root/README.md`. |
| `example_project/` | CMake project with three example programs (single TA, network of TA, Timed CLTLoc Game) and their models. It links the installed TARZAN library and is copied into the image at `/root/tarzan_example_project`. |
| `welcome.sh` | Welcome banner shown when an interactive shell starts in the container. It points users to `/root/README.md`. |
| `images/` | Created by `build_images.sh`. Holds the exported images. Git ignores it. |

---

## 1. Prerequisites

* **Docker** with BuildKit enabled (the default since Docker 23):
  * macOS / Windows: Docker Desktop.
  * Linux: Docker Engine + the `buildx` plugin.
* About **5 GB of free disk space** for each architecture (each image is ~1.8 GB, plus build
  cache; each exported `.tar.gz` is almost 0.6 GB).
* At least **8 GB of RAM assigned to Docker**. The Boost Spirit parser is compiled with
  `-O3` many times, and each compilation process uses a lot of memory.
  On Docker Desktop, set this in *Settings -> Resources -> Memory*.
* An internet connection during the build. The build downloads Ubuntu packages and
  Abseil, which `CMakeLists.txt` fetches with `FetchContent`.

### Building for a foreign architecture

To build the amd64 image on an Apple Silicon Mac (or the arm64 image on an x86 machine),
Docker must emulate the other CPU:

* **Docker Desktop (macOS / Windows):** works out of the box (QEMU / Rosetta).
  If Rosetta is available, enable *Settings -> General -> "Use Rosetta for x86_64/amd64
  emulation on Apple Silicon"*. It makes the amd64 build much faster.
* **Linux (Docker Engine):** install the emulators once:
  ```bash
  docker run --privileged --rm tonistiigi/binfmt --install all
  ```

Emulated builds are much slower than native ones. For reference, on an 8-core Apple M3 Mac
(Docker Desktop VM with 10 vCPUs and 24 GB of memory) the native arm64 build takes about 1.5 minutes and the
emulated amd64 build 5-9 minutes, plus the time to download the Ubuntu packages.

---

## 2. Building the images

All commands below are run from the **repository root**, the directory that contains
`CMakeLists.txt` and `artifact/`.

### 2.1 Using the helper script (recommended)

```bash
# Build BOTH images (arm64 + amd64) and export them to artifact/images/
./artifact/build_images.sh

# Build only one architecture
./artifact/build_images.sh arm64
./artifact/build_images.sh amd64

# Build without exporting the tarballs
SAVE=0 ./artifact/build_images.sh arm64

# Custom name / tag (e.g., a version number)
IMAGE_NAME=tarzan TAG=1.0 ./artifact/build_images.sh
```

The script creates:

| Image tag | Tarball |
|-----------|---------|
| `tarzan:latest-arm64` | `artifact/images/tarzan_latest_arm64.tar.gz` (+ `.sha256`) |
| `tarzan:latest-amd64` | `artifact/images/tarzan_latest_amd64.tar.gz` (+ `.sha256`) |

### 2.2 Using plain `docker build`

```bash
# arm64 image
docker build --platform linux/arm64 -f artifact/Dockerfile -t tarzan:latest-arm64 .

# amd64 (x86_64) image
docker build --platform linux/amd64 -f artifact/Dockerfile -t tarzan:latest-amd64 .
```

Note the final `.`: the build context must be the repository root, not `artifact/`.

Optional build arguments:

| Argument | Default | Meaning |
|----------|---------|---------|
| `BUILD_JOBS` | `0` (all cores) | Number of parallel compile jobs. Lower it, e.g. `--build-arg BUILD_JOBS=2`, if the build fails because it runs out of memory (`c++: fatal error: Killed signal terminated program cc1plus` or similar). |
| `UBUNTU_VERSION` | `26.04` | Ubuntu base image tag. |
| `TCHECKER_VERSION` | `v0.8` | TChecker git tag (or branch) to build. |
| `TCHECKER_REPO` | `https://github.com/ticktac-project/tchecker.git` | TChecker repository to clone. |

### 2.3 What happens during the build

1. Ubuntu packages are installed: clang 21 + `libomp-dev` (OpenMP), CMake 4, Boost 1.90
   (headers + filesystem + json), flex, bison, git, python3, `time`, `bc`, TeX Live (for the
   LaTeX benchmark tables), graphviz, vim/nano.
2. The build checks that LLVM's `libomp.so` is in the default linker path, and links it
   into `/usr/local/lib` if it is not. `CMakeLists.txt` links OpenMP through the plain
   library name `omp` (Homebrew `libomp` on macOS).
3. TChecker (`TCHECKER_VERSION`, default `v0.8`) is cloned from GitHub, compiled with
   g++ in Release mode and installed in `/opt/tchecker` (`tck-reach`, `tck-liveness`,
   `tck-simulate`, `tck-syntax` and `libtchecker_static.a`). `/opt/tchecker/bin` is
   added to the `PATH`. This step comes before the TARZAN sources are copied, so
   changing TARZAN does not rebuild TChecker.
   See [Section 6](#6-notes-on-linux-support) for the two small adjustments it needs on Ubuntu 26.04.
4. The repository is copied to `/TARZAN`. TARZAN is then configured and built with the
   unmodified `CMakeLists.txt`: `cmake -S /TARZAN -B /TARZAN/build && cmake --build /TARZAN/build`.
   This creates the static library and **all** executables.
5. TARZAN is installed with `cmake --install /TARZAN/build`, which is what
   `install_library.sh` does.
6. The example programs are built against the installed library and run, as a smoke test.
   The image build fails if the installation is broken or if an example does not give the
   expected answer.
7. The guide `artifact/ARTIFACT_GUIDE.md` is copied to `/root/README.md`.

The image runs as `root` and uses `clang`/`clang++` as the default compilers (TChecker
is the only component built with g++).
The `CC` and `CXX` environment variables are set, so CMake picks clang automatically.

---

## 3. Snapshots: exporting, sharing and loading the images

A Dockerfile-built image is an already working snapshot.

### 3.1 Export (done automatically by `build_images.sh`)

```bash
docker save --platform linux/arm64 tarzan:latest-arm64 | gzip > tarzan_latest_arm64.tar.gz
docker save --platform linux/amd64 tarzan:latest-amd64 | gzip > tarzan_latest_amd64.tar.gz
```

### 3.2 Load (on the user's machine)

These are the steps for someone who downloads the images instead of
building them. Only Docker is needed (Docker Desktop on macOS/Windows, Docker Engine on
Linux). The repository and the build tools are not needed.

**Step 1. Pick the image that matches your CPU.**

| `uname -m` prints | Machine | File to download |
|-------------------|---------|------------------|
| `arm64` or `aarch64` | Apple Silicon Macs, ARM Linux machines | `tarzan_latest_arm64.tar.gz` |
| `x86_64` | Intel/AMD machines (Linux, Windows, Intel Macs) | `tarzan_latest_amd64.tar.gz` |

On Windows, use the amd64 image (unless the machine has an ARM CPU) and run the commands below
in PowerShell or in a WSL terminal.

**Step 2. Download** the `.tar.gz` file and its `.sha256` file from Zenodo
(<https://doi.org/10.5281/zenodo.24786313>) into the same directory (almost 0.6 GB).

**Step 3 (optional). Verify the download**, from the directory that contains both files:

```bash
shasum -a 256 -c tarzan_latest_arm64.tar.gz.sha256     # macOS (or: sha256sum -c ... on Linux)
```

The command must print `tarzan_latest_arm64.tar.gz: OK`. Use the `amd64` file names on
Intel/AMD machines.

**Step 4. Load the image into Docker.** `docker load` accepts gzip-compressed archives
directly, so there is no need to decompress the file:

```bash
docker load -i tarzan_latest_arm64.tar.gz     # Apple Silicon / ARM machines
docker load -i tarzan_latest_amd64.tar.gz     # Intel / AMD machines
```

Loading takes a minute or two. It ends with `Loaded image: tarzan:latest-arm64`
(or `tarzan:latest-amd64`). The image keeps that name. Check that it is there:

```bash
docker images tarzan
```

**Step 5. Run it** as described in [Section 4](#4-running-the-container), e.g.
`docker run -it --name tarzan tarzan:latest-arm64`.

The `.tar.gz` file is no longer needed once the image is loaded. To remove the image later,
run `docker rmi tarzan:latest-arm64`.


### 3.3 Snapshot of a modified container

If you change a running container by hand and want to keep the changes, commit it
while keeping `bash` as the default command:

```bash
docker commit --change 'CMD ["/bin/bash"]' --change 'WORKDIR /root' \
    -m "Describe your changes" <container-name> tarzan:custom-arm64
```

Prefer editing the `Dockerfile` instead. It keeps the arm64 and amd64 images identical
and reproducible.

---

## 4. Running the container

```bash
# Apple Silicon / ARM
docker run -it --name tarzan tarzan:latest-arm64

# Intel / AMD
docker run -it --name tarzan tarzan:latest-amd64
```

You land in `/root`, next to the guide (`README.md`) and the example programs. A welcome
message points to the guide and lists the important paths.

* Leave the container with `exit`. Re-enter it later, with your changes still there,
  using `docker start -ai tarzan`.
* Use `docker run -it --rm ...` for a throw-away container.
* Delete the container with `docker rm tarzan`.

### Sharing files with the host

Mount a host directory to get results out of the container or to work on your own models
and programs with your host editor:

```bash
mkdir -p tarzan_output tarzan_work
docker run -it --name tarzan \
    -v "$PWD/tarzan_output:/TARZAN/output" \
    -v "$PWD/tarzan_work:/work" \
    tarzan:latest-arm64
```

* Everything TARZAN writes into `/TARZAN/output` (benchmark results, LaTeX tables, strategy
  graphs) appears in `./tarzan_output` on the host.
  The mounted directory starts **empty**. The subdirectories that the scripts and
  executables expect are created automatically each time an interactive shell starts.
* `./tarzan_work` is available as `/work` inside the container.

### Running the x86 image on Apple Silicon

`docker run --platform linux/amd64 ...` works on Apple Silicon through emulation, but it
is **considerably slower**. Use it only to check functionality, never to measure
performance. For benchmarks, always run the image that matches the host CPU.

---

## 5. Using TARZAN inside the container

### 5.1 Layout

| Path | Content |
|------|---------|
| `/TARZAN` | Full TARZAN source tree (repository root). |
| `/TARZAN/build` | CMake build directory. |
| `/TARZAN/executables/executableFile` | Built from `TARZAN/executableFile.cpp`, a development scratch file for quickly trying things out (not a demo; it does nothing by default). You can edit it and rebuild with `cmake --build /TARZAN/build --target executableFile`. |
| `/TARZAN/executables/benchmark_executables/` | Forward reachability benchmarks (built with `-DEARLY_EXIT`). |
| `/TARZAN/executables/backwards_executables/` | Backwards reachability benchmarks (built without `EARLY_EXIT`). |
| `/TARZAN/executables/games_executables/{production_cell,med_app}/` | Timed CLTLoc Games examples. |
| `/TARZAN/TARZAN/benchmarks/models/` | Benchmark models (Liana, Uppaal and TChecker formats). |
| `/TARZAN/TARZAN/examples/` | Example TA, networks, arenas and CLTLoc formulae. |
| `/TARZAN/output/` | Results produced by the scripts. |
| `/usr/local/include/TARZAN/` | Installed headers. |
| `/usr/local/lib/libTARZAN.a` | Installed library. |
| `/usr/local/lib/cmake/TARZAN/` | CMake package files (`find_package(TARZAN)`). |
| `/usr/local/include/absl`, `/usr/local/lib/cmake/absl` | Abseil, installed together with TARZAN. |
| `/root/README.md` | Guide to the artifact (from `artifact/ARTIFACT_GUIDE.md`). |
| `/root/tarzan_example_project` | Example programs that use the installed library. |
| `/opt/tchecker/bin/` | TChecker executables (`tck-reach`, `tck-liveness`, `tck-simulate`, `tck-syntax`), on the `PATH`. |
| `/opt/tchecker/include`, `/opt/tchecker/lib` | TChecker headers and static library. |

### 5.2 Forward reachability benchmarks

All forward reachability scripts are in `/TARZAN/TARZAN/benchmarks/benchmark_scripts`.
In every command below, `<num_runs>` is how many times each instance is run (results
are averaged) and `<timeout>` is the time limit per instance, in seconds.

A larger timeout covers more instances but takes longer. On the paper's machine the full
suite used 5 runs and a 600 s timeout, which takes many hours. Start with small values,
e.g. `1 30`.

#### TARZAN vs TChecker (recommended)

```bash
cd /TARZAN/TARZAN/benchmarks/benchmark_scripts

# <num_runs> <timeout> <path/to/uppaal/verifyta> <path/to/tck-reach>
./run_all.sh 1 30 "" /opt/tchecker/bin/tck-reach
```

`run_all.sh` does the following, in order:

1. Deletes the results of previous runs from `/TARZAN/output`.
2. Runs Uppaal. The image has no Uppaal, so the Uppaal path is passed as the empty
   string `""`. The script prints `Error: UPPAAL executable not found at:` and moves on.
   **This is expected.**
3. Runs TChecker on all models: results in `/TARZAN/output/benchmark_tchecker_results/`.
4. Runs TARZAN on all models: results in `/TARZAN/output/benchmark_tarzan_results/`.
5. Writes `/TARZAN/output/benchmark_summary.txt`, a detailed comparison of all instances.
6. Writes the LaTeX tables and their PDF in `/TARZAN/output/latex_results/`
   (`benchmark_tables.tex`, `benchmark_results.tex`, `benchmark_results.pdf`).
   The Uppaal columns are empty.

Some benchmark families have no TChecker version of their models (no `tck/` folder):
`bando`, `fas`, `flipflop`, `flipflopPunctual` and the `*Broadcast` / `*Committed`
variants. For those, the summary shows `No results available` for TChecker. **This is
expected**.

For reference: with `./run_all.sh 1 1 "" /opt/tchecker/bin/tck-reach` (1 run, 1 s
timeout) the whole pipeline takes about 3.5 minutes in the arm64 container on an Apple
M3 Mac.

Mount a host directory on `/TARZAN/output` ([Section 4](#sharing-files-with-the-host)) to
read the summary and the PDF on the host.

#### Single tools

```bash
cd /TARZAN/TARZAN/benchmarks/benchmark_scripts

./benchmark_tarzan.sh <num_runs> <timeout>                                 # TARZAN only
./benchmark_tchecker.sh /opt/tchecker/bin/tck-reach <num_runs> <timeout>   # TChecker only

./generate_benchmark_summary.sh     # summary of whatever results are present
python3 generate_latex_tables.py    # LaTeX/PDF tables from the summary
```

#### Using TChecker directly

The TChecker version of every benchmark model is in
`/TARZAN/TARZAN/benchmarks/models/<benchmark>/tck/`. For example:

```bash
tck-reach -a covreach -s bfs /TARZAN/TARZAN/benchmarks/models/simple/tck/simple_0001_01/simple_0007.tck
```

See `tck-reach -h` and the [TChecker wiki](https://github.com/ticktac-project/tchecker/wiki)
for the options.

#### Adding Uppaal (optional)

Uppaal is not included because it needs a license. To include it in the comparison,
copy a Linux build of Uppaal 5 into the container (e.g. via a mounted directory), set
up its license, and pass the path of `verifyta` as the third argument:

```bash
./run_all.sh 1 30 /work/uppaal/bin/verifyta /opt/tchecker/bin/tck-reach
```

Check that your Uppaal distribution runs on the image's architecture (`uname -m`).

### 5.3 Backwards reachability benchmarks

```bash
cd /TARZAN/TARZAN/benchmarks_backwards/backwards_scripts
./run_backwards_tests.sh
```

Results: `/TARZAN/output/backwards_tarzan_results/`.

### 5.4 Timed CLTLoc Games

```bash
cd /TARZAN/TARZAN/benchmarks_games/games_scripts
./run_games_tests.sh 1 production_cell
./run_games_tests.sh 1 med_app
```

Results: `/TARZAN/output/games_tarzan_results/`.
Strategy graphs in `.dot` format can be rendered with graphviz, for example
`dot -Tpdf g1.dot -o g1.pdf`.

### 5.5 Running a single benchmark executable

The benchmark executables take the directory that contains the model as their argument
(the trailing `/` is required):

```bash
cd /TARZAN/TARZAN/benchmarks/benchmark_scripts
../../../executables/benchmark_executables/simple ../models/simple/liana/simple_0001_01/
```

The games executables use paths relative to their own directory, so run them from there:

```bash
cd /TARZAN/executables/games_executables/production_cell
./pc_F_win
```

### 5.6 Writing your own models and C++ programs

TARZAN is installed system-wide. Any CMake project can use it with two lines:

```cmake
find_package(TARZAN REQUIRED)
target_link_libraries(<your_target> PRIVATE TARZAN::TARZAN)
```

and include headers as `#include "TARZAN/<path>/<header>.h"`, for example:

```cpp
#include "TARZAN/headers/library.h"
#include "TARZAN/regions/RTS.h"
```

Complete, working examples are in `/root/tarzan_example_project` (the same files as
`artifact/example_project/` in the repository):

| Program | What it does |
|---------|--------------|
| `ta_reachability.cpp` | Forward reachability on a single TA. The target location is given **by name** and converted with `getLocationsToInt().at(name)`. |
| `network_reachability.cpp` | Forward reachability on a network of TA (one `.txt` per automaton in a folder). Targets are given as `automaton.location`. |
| `timed_game.cpp` | Solves a Timed CLTLoc Game (arena + CLTLoc formula) and optionally writes the winning strategy graph in `.dot` format. |

```bash
cd /root/tarzan_example_project
cmake -S . -B build
cmake --build build
./build/ta_reachability      models/ta/coffee_machine.txt Goal
./build/network_reachability models/network/train_gate train.in gate.up
./build/timed_game           models/game/arena.txt models/game/winning_condition.txt strategy.dot
```

Part B of the guide (`/root/README.md`) walks through these examples step by step,
including how to modify the models and write a new program.

> **Important: `EARLY_EXIT`.** `CMakeLists.txt` compiles the installed `libTARZAN.a` with
> `-DEARLY_EXIT`, the same configuration used by the forward benchmark executables. With this
> flag, `forwardReachability()` (both `region::RTS` and `networkOfTA::RTSNetwork`) prints its
> results (goal reachable or not, number of regions, time) and then **terminates the program**
> with `std::quick_exit(EXIT_SUCCESS)`. Code placed after the call never runs. Backward
> reachability and Timed CLTLoc Games are not affected.
>
> The flag is set on the object library in `CMakeLists.txt`
> (`target_compile_definitions(TARZAN_OBJECTS PUBLIC EARLY_EXIT)`), so every target linking
> `TARZAN` inherits it. The only targets built without it are the backwards reachability
> executables (`CMakeLists.txt`, "Collect all .cpp files from backwards_executables directory"):
> one per file in `TARZAN/benchmarks_backwards/backwards_executables/`, each compiling the library
> sources (`LIBRARY_SOURCES`) directly instead of linking `libTARZAN.a`. Do not add your own
> programs to that directory: `run_backwards_tests.sh` runs every executable it finds there.
>
> If your program needs the regions returned by `forwardReachability()`, install a second copy
> of TARZAN without `EARLY_EXIT` in its own directory, `/opt/tarzan_no_early_exit`, and build
> your project against it. `-UEARLY_EXIT` in `CMAKE_CXX_FLAGS` cancels the `-DEARLY_EXIT` added
> by `CMakeLists.txt`, so no file has to be edited. The default installation in `/usr/local`
> (used by the benchmarks) is not overwritten, and the two copies coexist:
>
> ```bash
> # Work on a copy of the sources: CMakeLists.txt always writes the libraries into
> # <sources>/output/TARZAN/lib, so building from /TARZAN would overwrite the EARLY_EXIT
> # library of the default build (and relink the benchmarks against the new one).
> mkdir -p /tmp/tarzan_no_early_exit_src
> cd /TARZAN && cp -r $(ls -A | grep -v -x -e build -e output -e executables) /tmp/tarzan_no_early_exit_src/
> cd /tmp/tarzan_no_early_exit_src
>
> # Build the library and Abseil (the install step needs all Abseil libraries):
> cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-UEARLY_EXIT"
> cmake --build build --target TARZAN -j"$(nproc)"
> cmake --build build/_deps/abseil-cpp-build -j"$(nproc)"
>
> # Install headers and libraries under /opt/tarzan_no_early_exit instead of /usr/local:
> cmake --install build --prefix /opt/tarzan_no_early_exit
>
>
> # Build your project against this copy: CMAKE_PREFIX_PATH tells find_package(TARZAN)
> # to look in /opt/tarzan_no_early_exit before /usr/local.
> cd /root/tarzan_example_project
> cmake -S . -B build_no_early_exit -DCMAKE_PREFIX_PATH=/opt/tarzan_no_early_exit
> cmake --build build_no_early_exit
> ./build_no_early_exit/ta_reachability models/ta/coffee_machine.txt Goal   # now also prints the witness region
> ```

To start your own project, copy the example and change it:

```bash
cp -r /root/tarzan_example_project /work/my_project     # /work = mounted host directory
cd /work/my_project && rm -rf build
# add your models (Liana DSL .txt files) to models/, write my_analysis.cpp,
# and add my_analysis to the list of programs in CMakeLists.txt
cmake -S . -B build && cmake --build build && ./build/my_analysis
```

Useful references for writing models and programs:

* Liana DSL grammar: comments at the top of `/TARZAN/TARZAN/parser/ast.h`.
* Example models: `/TARZAN/TARZAN/examples/` and `/TARZAN/TARZAN/benchmarks/models/*/liana/`.
* Example programs that call the API: `/TARZAN/TARZAN/benchmarks/benchmark_executables/*.cpp`,
  `/TARZAN/TARZAN/benchmarks_backwards/backwards_executables/*.cpp` and
  `/TARZAN/TARZAN/benchmarks_games/games_executables/*/*.cpp`.
* Wiki: <https://github.com/andreamanini98/TARZAN/wiki>
* API documentation: <https://andreamanini98.github.io/TARZAN/>

### 5.7 Changing TARZAN itself

The full source tree is in `/TARZAN`. After changing it, rebuild and reinstall:

```bash
cmake --build /TARZAN/build -j"$(nproc)"     # rebuild library + all executables
cmake --install /TARZAN/build                # reinstall the library in /usr/local
```

Or use the script shipped with the repository, which rebuilds only the library and
installs it:

```bash
cd /TARZAN && ./install_library.sh
```

---

## 6. Notes on Linux support

* The repository `CMakeLists.txt` is used **without modifications**. The Dockerfile uses
  clang (as on macOS) and makes sure LLVM's `libomp.so` is in the linker path, so the
  `-Xpreprocessor -fopenmp` / `omp` OpenMP setup written for Homebrew also works on Ubuntu.
  The Homebrew include/link directories in `CMakeLists.txt` do not exist on Ubuntu,
  and the build ignores them.
* Ubuntu uses GCC's C++ standard library (libstdc++), while macOS uses LLVM's libc++.
  Two source constructs that only compiled with libc++ were fixed in the repository:
  * `TARZAN/regions/RTSArena.cpp` used `std::queue` without `#include <queue>`. libc++
    includes it indirectly, libstdc++ does not.
  * The `med_app` games executables declared `constexpr std::string` variables holding
    file names longer than 15 characters. libstdc++ can only build such strings at
    compile time up to 15 characters (libc++ up to 22). They are now `const std::string`.
* The build uses Boost 1.90 from the Ubuntu repositories and libstdc++. Homebrew and
  libc++, which an earlier version of the artifact needed, are no longer required.
* TARZAN was developed and tuned on macOS. Memory management differs between Linux
  containers and macOS, so timings, timeouts (TO) and out-of-memory (OOM) results may
  differ from those obtained on macOS.
* TChecker v0.8 needs two adjustments on Ubuntu 26.04, both applied automatically by the
  Dockerfile:
  * It declares `cmake_minimum_required(VERSION 2.8.12)`, which CMake 4 refuses.
    The Dockerfile configures it with `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`.
  * `tck-simulate` uses `boost::json::error_code`, an alias that Boost 1.90 removed.
    The Dockerfile replaces it with `boost::system::error_code`, the type the alias
    stood for. `tck-reach`, the tool used in the benchmarks, is not affected.
* **Time measurements use a monotonic clock on Linux.** Inside Docker Desktop, the wall
  clock of the Linux VM is periodically re-synchronized with the host clock, also while a
  benchmark is running. Durations computed from it could be off by a few hundred
  milliseconds, and some even came out negative (e.g. `Total exec time: -585 ms`). For
  this reason:
  * TARZAN measures its verification time (`Total time`) with `std::chrono::steady_clock`
    (`RTS.cpp`, `RTSArena.cpp`, `networkOfTA/RTSNetwork.cpp`) instead of
    `std::chrono::high_resolution_clock`. On Linux (libstdc++) the latter is the wall
    clock, while on macOS (libc++) it was already a monotonic clock, so the results
    obtained on macOS are not affected.
  * The benchmark scripts (`helpers/sh_single_ta.sh`, `helpers/sh_network_ta.sh`,
    `benchmark_tchecker.sh`, `benchmark_uppaal.sh`) measure the total execution time of
    each run (`Total exec time`) with a `now_ms` function. On Linux, `now_ms` reads
    `CLOCK_MONOTONIC` through Perl's `Time::HiRes` (included in Ubuntu), because GNU `date`
    can only read the wall clock. It falls back to `date` when `Time::HiRes` is missing.
    On macOS the scripts still use `gdate`, as before.
  * Starting Perl takes slightly longer than starting `date`, so the total execution time
    of very short runs can be 1-2 ms higher than with `date`. This overhead is the same for
    all tools.
  * `generate_latex_tables.py` keeps the sign of the times it reads, so a wrong
    measurement would appear as a negative number in the tables instead of being
    silently turned into a positive one.
* Containers can only use the CPUs and memory that Docker allows. On Docker Desktop,
  check *Settings -> Resources* before running heavy benchmarks.

---

## 7. Troubleshooting

| Problem | Solution |
|---------|----------|
| Build fails with `Killed signal terminated program cc1plus` | Not enough memory: give Docker more RAM or build with `--build-arg BUILD_JOBS=2` (or `1`). |
| `exec format error` when building/running the foreign architecture | Install emulators (`docker run --privileged --rm tonistiigi/binfmt --install all`) or enable Rosetta in Docker Desktop. |
| Build fails while cloning TChecker or fetching Abseil (`git clone` error) | Check the internet connection / proxy settings of the Docker daemon, then retry. |
| `docker save --platform` not recognized | Old Docker version: drop the `--platform` flag (`docker save tarzan:latest-arm64 \| gzip > ...`). |
| Negative `Total exec time` in `benchmark_summary.txt` (e.g. `-585 ms`) | The results come from an older image, whose scripts timed each run with `date`: that reads the clock of Docker's VM, which Docker re-synchronizes with the host during the run. The current image uses a monotonic clock (see section 6). Run the benchmarks again in a container created from the current image. |
| Benchmarks much slower than expected | Make sure you are running the image that matches your CPU (arm64 on Apple Silicon), and that Docker can use enough CPUs/RAM. |
| Results written in the container are lost | The container was started with `--rm`, or no host directory was mounted. See [Sharing files with the host](#sharing-files-with-the-host). |
