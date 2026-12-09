# Welcome to the TARZAN Artifact!

This Docker image provides a ready-to-use **Ubuntu 26.04** environment containing
**TARZAN** (Timed Automata Region and Zone library for real-time systems ANalysis), a
region-based library for the verification of (networks of) Timed Automata (TA) and for
solving Timed CLTLoc Games.

The Artifact lets you:

1. **reproduce the experimental evaluation of TARZAN**: forward reachability against
   TChecker, backward reachability, and Timed CLTLoc Games ([Part A](#part-a---reproducing-the-benchmarks));
2. **write and solve your own models**, by writing C++ programs that call the TARZAN API
   ([Part B](#part-b---handmade-examples-writing-and-solving-your-own-models)).

Everything is already built and installed. You do not need to compile TARZAN.

You can open this file at any time with `less /root/README.md` (press `q` to quit).

---

## Contents

- [What is in the Artifact](#what-is-in-the-artifact)
- [Considerations about the Artifact](#considerations-about-the-artifact)
- [Before you start: saving your work and your results](#before-you-start-saving-your-work-and-your-results)
- [Part A - Reproducing the benchmarks](#part-a---reproducing-the-benchmarks)
  - [A.1 Quick sanity check (about 5 minutes)](#a1-quick-sanity-check-about-5-minutes)
  - [A.2 Forward reachability: TARZAN vs TChecker](#a2-forward-reachability-tarzan-vs-tchecker)
  - [A.3 Backward reachability](#a3-backward-reachability)
  - [A.4 Timed CLTLoc Games](#a4-timed-cltloc-games)
  - [A.5 Gathering and interpreting the results](#a5-gathering-and-interpreting-the-results)
- [Part B - Handmade examples: writing and solving your own models](#part-b---handmade-examples-writing-and-solving-your-own-models)
  - [B.1 Build the example programs](#b1-build-the-example-programs)
  - [B.2 Reachability on a single Timed Automaton](#b2-reachability-on-a-single-timed-automaton)
  - [B.3 Modify the model and check again](#b3-modify-the-model-and-check-again)
  - [B.4 Reachability on a network of Timed Automata](#b4-reachability-on-a-network-of-timed-automata)
  - [B.5 Solving a Timed CLTLoc Game and drawing the winning strategy](#b5-solving-a-timed-cltloc-game-and-drawing-the-winning-strategy)
  - [B.6 Writing your own program from scratch](#b6-writing-your-own-program-from-scratch)
  - [B.7 Liana cheat sheet (the modeling language)](#b7-liana-cheat-sheet-the-modeling-language)
- [References](#references)

---

## What is in the Artifact

```
/root
|-- README.md                      <- this guide
`-- tarzan_example_project         <- handmade examples (Part B)
    |-- CMakeLists.txt
    |-- ta_reachability.cpp        <- reachability on a single TA
    |-- network_reachability.cpp   <- reachability on a network of TA
    |-- timed_game.cpp             <- Timed CLTLoc Game solving + strategy synthesis
    `-- models
        |-- ta/coffee_machine.txt
        |-- network/train_gate/{train,gate,controller}.txt
        `-- game/{arena,winning_condition}.txt

/TARZAN                            <- TARZAN source tree (GitHub repository)
|-- CMakeLists.txt
|-- build                          <- CMake build directory
|-- executables                    <- all pre-built executables
|   |-- benchmark_executables      <- forward reachability benchmarks
|   |-- backwards_executables      <- backward reachability benchmarks
|   `-- games_executables          <- Timed CLTLoc Games (production_cell, med_app)
|-- output                         <- all results end up here
`-- TARZAN
    |-- benchmarks                 <- forward reachability: models/ and benchmark_scripts/
    |-- benchmarks_backwards       <- backward reachability: backwards_scripts/
    |-- benchmarks_games           <- Timed CLTLoc Games: models/ and games_scripts/
    |-- examples                   <- more example models (TA, networks, arenas, formulae)
    `-- parser/ast.h               <- full grammar of the Liana modeling language

/usr/local/include/TARZAN, /usr/local/lib/libTARZAN.a   <- installed TARZAN library
/opt/tchecker/bin                  <- TChecker v0.8 (tck-reach, ...), on the PATH
```

Installed tools: clang 21 (with OpenMP), CMake, Boost 1.90, Python 3, pdflatex (TeX Live),
graphviz (`dot`), `vim`, `nano`.

---

## Considerations about the Artifact

- **Hardware matters.** TARZAN was developed and evaluated on macOS (MacBook Pro, Apple M3,
  24 GB of RAM). Inside Docker, TARZAN can only use the CPUs and memory that Docker allows
  (on Docker Desktop: *Settings -> Resources*). With fewer resources you will see more
  Time-Out (TO) and Out-Of-Memory (OOM) results than in the paper. This is expected.
- **Linux vs macOS.** Memory management differs between a Linux container and macOS, so
  absolute times and memory figures may differ from the paper. The relative behavior of the
  tools should be comparable.
- **Use the image that matches your CPU.** There is an arm64 image (Apple Silicon, ARM) and an
  amd64 image (Intel/AMD). Running the amd64 image on Apple Silicon works through emulation, but
  it is much slower and must not be used to measure performance.
- **Uppaal is not included** because it needs a license. The tables therefore contain only
  TARZAN and TChecker. If you have a license you can still add Uppaal ([A.2](#a2-forward-reachability-tarzan-vs-tchecker)).
- **Timeouts and OOM messages printed during the runs are normal.** Once a script is started,
  wait until it completes.

---

## Before you start: saving your work and your results

Files you create in a container survive only as long as that container exists.

- If you started the container with a name (e.g. `docker run -it --name tarzan <image>`), you can
  leave it with `exit` and re-enter it later, with all your files still there:
  ```bash
  docker start -ai tarzan          # on the host
  ```
- To copy the results to your machine, run this **on the host**, in another terminal:
  ```bash
  docker cp tarzan:/TARZAN/output ./tarzan_output
  docker cp tarzan:/root/tarzan_example_project ./my_tarzan_examples
  ```
- Alternatively, start the container with a host directory mounted. Everything written to
  `/TARZAN/output` then appears directly on the host:
  ```bash
  docker run -it --name tarzan -v "$PWD/tarzan_output:/TARZAN/output" <image>
  ```

If the container was started with `--rm`, everything is lost when you exit.

---

# Part A - Reproducing the benchmarks

All forward reachability scripts must be run from their own directory. In every command:

- `<num_runs>` is how many times each instance is executed (the results are averaged);
- `<timeout>` is the time limit for a single instance, in seconds.

The paper uses **5 runs and a 600 s timeout**. That configuration takes **many hours**
(more than 12 hours on the authors' machine), so we suggest starting with smaller values.

## A.1 Quick sanity check (about 5 minutes)

This runs the complete forward reachability pipeline with 1 run and a 1 s timeout. Most of
the large instances time out, but every step of the pipeline is exercised.

```bash
cd /TARZAN/TARZAN/benchmarks/benchmark_scripts
./run_all.sh 1 1 "" /opt/tchecker/bin/tck-reach
```

At the very beginning you will see `Error: UPPAAL executable not found at:`. This is
expected: Uppaal is not installed, and the script skips it. The script then runs TChecker,
TARZAN, and finally generates the summary and the tables. On an Apple M3 Mac this took about
3.5 minutes.

Check that it worked:

```bash
less /TARZAN/output/benchmark_summary.txt
ls /TARZAN/output/latex_results          # benchmark_results.pdf, .tex files
```

## A.2 Forward reachability: TARZAN vs TChecker

**Step 1.** Go to the scripts directory:

```bash
cd /TARZAN/TARZAN/benchmarks/benchmark_scripts
```

**Step 2.** Run the comparison. Choose one of the configurations below:

```bash
# Small configuration: 1 run, 30 s timeout (a subset of the paper results; tens of minutes or more)
./run_all.sh 1 30 "" /opt/tchecker/bin/tck-reach

# Paper configuration: 5 runs, 600 s timeout (many hours)
./run_all.sh 5 600 "" /opt/tchecker/bin/tck-reach
```

The arguments of `run_all.sh` are
`<num_runs> <timeout> <path/to/uppaal/verifyta> <path/to/tck-reach>`. The empty `""` means
"no Uppaal".

`run_all.sh` performs, in order:

1. it deletes the results of previous runs from `/TARZAN/output`;
2. it runs Uppaal (skipped, see above);
3. it runs TChecker on all models (`/TARZAN/output/benchmark_tchecker_results/`);
4. it runs TARZAN on all models (`/TARZAN/output/benchmark_tarzan_results/`);
5. it writes the detailed summary `/TARZAN/output/benchmark_summary.txt`;
6. it writes the LaTeX tables and their PDF in `/TARZAN/output/latex_results/`.

**Step 3.** Read the results ([A.5](#a5-gathering-and-interpreting-the-results)).

**Running a single tool.** You can also run each tool on its own, then generate the summary
and the tables from whatever results are present:

```bash
./benchmark_tarzan.sh <num_runs> <timeout>
./benchmark_tchecker.sh /opt/tchecker/bin/tck-reach <num_runs> <timeout>
./generate_benchmark_summary.sh
python3 generate_latex_tables.py
```

**Running a single instance.** Each benchmark family has its models in
`../models/<family>/liana/<instance>/` (TARZAN), `tck/<instance>/` (TChecker) and
`xta/` (Uppaal). The TARZAN benchmark executable takes the directory of the instance
(the trailing `/` is required). For example, for the instance `flower_02`:

```bash
cd /TARZAN/TARZAN/benchmarks/benchmark_scripts

# TARZAN
../../../executables/benchmark_executables/flower ../models/flower/liana/flower_02/

# TChecker: the label to reach is stored in labels.txt (here: goal)
tck-reach -a covreach -s bfs -l "$(cat ../models/flower/tck/flower_02/labels.txt)" \
    ../models/flower/tck/flower_02/flower_02.tck
```

Both tools answer that the goal is reachable. Use `ls ../models/` and
`ls ../models/<family>/liana/` to see the available families and instances. Some
executables (networks of TA) also take a second argument; see how they are called in
`benchmark_tarzan.sh`.

**Adding Uppaal (optional).** If you have a Linux build of Uppaal 5 for your architecture and
a valid license, copy it into the container and pass the path of `verifyta` as the third
argument:

```bash
./run_all.sh 1 30 /path/to/uppaal/bin/verifyta /opt/tchecker/bin/tck-reach
```

## A.3 Backward reachability

```bash
cd /TARZAN/TARZAN/benchmarks_backwards/backwards_scripts
./run_backwards_tests.sh
```

The script runs every executable in `/TARZAN/executables/backwards_executables/` and writes
one text file per benchmark family to `/TARZAN/output/backwards_tarzan_results/`
(`fischer.txt`, `flower.txt`, `generic.txt`, `trainAHV93.txt`). Some experiments,
`flower` in particular, take a long time. Wait until the script completes.

## A.4 Timed CLTLoc Games

```bash
cd /TARZAN/TARZAN/benchmarks_games/games_scripts

# <num_runs> <benchmark_directory_name>
./run_games_tests.sh 1 production_cell
./run_games_tests.sh 1 med_app
```

Results go to `/TARZAN/output/games_tarzan_results/<benchmark>/`, one file per experiment.
Each file reports the winner (`VICTORY` = the controller wins), the time and the peak memory.
Executables whose name starts with `strat_` also synthesize the corresponding strategy graph. Each experiment is also run once more as an unmeasured warm-up, so
`<num_runs>` = 1 executes every experiment twice. `production_cell` completes in seconds, but
some `med_app` strategy experiments take more than 15 minutes per run and a few GB of RAM
(on an Apple M3 Mac with 10 CPUs assigned to Docker): `med_app` can take more than an hour in
total. The games use OpenMP and all the CPUs available to the container.

A single game can be run from its own directory (the models are referenced with relative
paths):

```bash
cd /TARZAN/executables/games_executables/production_cell
./pc_F_win
```

The strategy executables write their strategy graph to
`/TARZAN/output/strategy_graphs/g1.dot`. Turn it into a PDF with:

```bash
dot -Tpdf /TARZAN/output/strategy_graphs/g1.dot -o /TARZAN/output/strategy_graphs/g1.pdf
```

## A.5 Gathering and interpreting the results

After running the scripts, `/TARZAN/output` has the following structure:

```
/TARZAN/output
|-- benchmark_summary.txt          <- forward reachability: detailed results of all tools
|-- latex_results
|   |-- benchmark_results.pdf      <- forward reachability tables (PDF)
|   |-- benchmark_results.tex      <- full LaTeX document
|   `-- benchmark_tables.tex       <- tables only
|-- benchmark_tarzan_results       <- raw TARZAN results, one folder per benchmark family
|-- benchmark_tchecker_results     <- raw TChecker results, one folder per benchmark family
|-- benchmark_uppaal_results       <- empty (Uppaal not included)
|-- backwards_tarzan_results       <- backward reachability results (.txt)
|-- games_tarzan_results           <- Timed CLTLoc Games results (production_cell, med_app)
|-- strategy_graphs                <- strategy graphs (.dot) synthesized by the games
`-- TARZAN                         <- copy of the library headers and archive (ignore it)
```

- **`latex_results/benchmark_results.pdf`** contains the forward reachability tables,
  comparing TARZAN and TChecker on every instance: explored regions/states, time, and memory.
  `TO` means timeout, `OOM` means out of memory, `---` means not available. The Uppaal columns
  are empty. A run killed by the operating system because the container ran out of memory
  appears instead as `ERROR: Execution failed` in the summary and `---` in the tables. With
  24 GB of RAM this happens, for example, to TChecker on the largest `medicalWorkflow`
  instances.
- **`benchmark_summary.txt`** has far more detail than the tables. Look up an instance by
  searching for its name (e.g. `/flower` in `less`).
- Some benchmark families have no TChecker version of their models: `bando`, `fas`,
  `flipflop`, `flipflopPunctual`, and the `*Broadcast` / `*Committed` variants. For these,
  TChecker shows `No results available`. This is expected.
- **`backwards_tarzan_results/*.txt`** contain the backward reachability experiments.
  `generic.txt` contains additional experiments illustrating details of the region
  abstraction.
- The raw `benchmark_*_results` folders can usually be ignored, because the summary
  organizes them better.
- **Two kinds of time.** The verification time (`Total time` for TARZAN, `Running time` for
  TChecker) is measured by the tools themselves. The total execution time (`Total exec time`)
  is measured by the benchmark scripts around the whole process, so it also includes
  start-up and parsing. Both are measured with a monotonic clock, which is never adjusted.
  This matters inside Docker: the wall clock of Docker's virtual machine is periodically
  re-synchronized with the host clock, and durations computed from it could be off by a few
  hundred milliseconds, or even negative. TARZAN uses `std::chrono::steady_clock`, and the
  scripts read `CLOCK_MONOTONIC` through a small Perl call (`now_ms` in the scripts), which
  adds 1-2 ms to the total execution time of each run.

To read the PDF, copy it to your machine (on the host:
`docker cp tarzan:/TARZAN/output/latex_results/benchmark_results.pdf .`) or use a mounted
directory (see [Before you start](#before-you-start-saving-your-work-and-your-results)).

---

# Part B - Handmade examples: writing and solving your own models

TARZAN is installed as a C++ library. To analyze a model you:

1. write the model as a `.txt` file in the **Liana** language
   ([B.7](#b7-liana-cheat-sheet-the-modeling-language));
2. write a small C++ program that parses the model and calls the analysis you need;
3. compile it with CMake (`find_package(TARZAN)`) and run it.

The directory `/root/tarzan_example_project` contains three ready-made programs and their
models. The steps below walk through them, then show how to write your own.

> **Note: `EARLY_EXIT`.** The installed library is compiled with `-DEARLY_EXIT`, the same
> configuration used for the forward reachability benchmarks. With it, `forwardReachability()`
> prints its result (`Goal is reachable` / `Goal is not reachable`, the number of explored
> regions, the time) and then **ends the program**. Code written after that call is never
> executed. Backward reachability and Timed CLTLoc Games are not affected.
>
> In `/TARZAN/CMakeLists.txt` the flag is set on the library objects
> (`target_compile_definitions(TARZAN_OBJECTS PUBLIC EARLY_EXIT)`). The only targets built
> without it are the backwards reachability executables (block "Collect all .cpp files from
> backwards_executables directory"), which compile the library sources directly instead of
> linking `libTARZAN.a`. Do not put your own programs in
> `TARZAN/benchmarks_backwards/backwards_executables/`: `run_backwards_tests.sh` runs every
> executable built from there.
>
> If you need the regions returned by `forwardReachability()`, install a second copy of TARZAN
> without `EARLY_EXIT` in its own directory, `/opt/tarzan_no_early_exit` (`-UEARLY_EXIT` cancels
> the flag, no file needs to be edited), and build your project against it. The installation in
> `/usr/local` used by the benchmarks is not overwritten, and the two copies coexist:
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
> ./build_no_early_exit/ta_reachability models/ta/coffee_machine.txt Goal   # also prints the witness region
> ```

## B.1 Build the example programs

```bash
cd /root/tarzan_example_project
cmake -S . -B build
cmake --build build
```

This creates three executables in `build/`: `ta_reachability`, `network_reachability` and
`timed_game`.

## B.2 Reachability on a single Timed Automaton

The model `models/ta/coffee_machine.txt` describes a coffee machine with two clocks:

```
create automaton coffee_machine
{
    clocks
    {
        x, y;
    }

    actions
    {
        coin, brew, serve, refund;
    }

    locations
    {
        Idle    <ini: T>,
        Paid    <ini: F, inv: [(x, <=, 5)]>,
        Brewing <ini: F, inv: [(y, <=, 3)]>,
        Goal    <ini: F>;
    }

    transitions
    {
        (Idle,    coin,   [(x, >=, 0)],              [x, y], Paid),
        (Paid,    brew,   [(x, >=, 1)],              [y],    Brewing),
        (Paid,    refund, [(x, ==, 5)],              [x],    Idle),
        (Brewing, serve,  [(y, ==, 3), (x, <=, 7)],  [],     Goal);
    }
}
```

After a coin is inserted, the user has up to 5 time units to start brewing (at least 1 time unit after
paying), otherwise the coin is refunded. Brewing takes exactly 3 time units, and the coffee
is served only if at most 7 time units have passed since the coin was inserted.

**Question:** can the machine reach location `Goal`?

```bash
./build/ta_reachability models/ta/coffee_machine.txt Goal
```

Expected output (the numbers may vary):

```
Checking whether location 'Goal' is reachable...

Goal is reachable
Number of regions: 81
Total time       : 54 microseconds.
```

The program takes the target location **by name**. Internally, it converts the name into the
integer id used by TARZAN, with the same technique used in the benchmarks (see
`/TARZAN/TARZAN/benchmarks/benchmark_executables/flower.cpp`):

```cpp
const region::RTS regionTransitionSystem(automaton);
const auto &locToIntMap = regionTransitionSystem.getLocationsToInt();
const int goal = locToIntMap.at("Goal");
const std::vector<region::Region> res = regionTransitionSystem.forwardReachability(goal, BFS);
```

`BFS` can be replaced by `DFS`. Passing a location that does not exist prints the list of
available locations.

## B.3 Modify the model and check again

Brewing can start at most 5 time units after the coin and lasts 3 time units. So if coffee
had to be served within **3** time units from the coin, `Goal` would become unreachable. Let's
verify it.

**Step 1.** Open the model with an editor (`nano` is the simplest: `Ctrl+O` saves, `Ctrl+X`
exits):

```bash
nano models/ta/coffee_machine.txt
```

**Step 2.** In the `serve` transition, change `(x, <=, 7)` into `(x, <=, 3)` and save. You can
also do it with a single command:

```bash
sed -i 's/(x, <=, 7)/(x, <=, 3)/' models/ta/coffee_machine.txt
```

**Step 3.** Run the analysis again. **No recompilation is needed:** the model is read at run
time.

```bash
./build/ta_reachability models/ta/coffee_machine.txt Goal
```

```
Goal is not reachable
Number of regions: 122
...
```

Change the guard back to `(x, <=, 7)` to restore the original model.

## B.4 Reachability on a network of Timed Automata

The folder `models/network/train_gate/` contains the classic train-gate-controller example.
It is a network of three automata (`train.txt`, `gate.txt`, `controller.txt`) that
synchronize on actions:

- `approach!` (output) in the train synchronizes with `approach?` (input) in the controller;
- the controller lowers and raises the gate through `lower` / `raise`.

The program takes the folder and one or more `automaton.location` targets. Automata that are
not mentioned can be in any location.

**Safety question:** can the train be in the crossing (`in`) while the gate is still `up`?

```bash
./build/network_reachability models/network/train_gate train.in gate.up
```

```
Goal is not reachable
```

The system is safe. As a comparison, the train can be in the crossing with the gate `down`:

```bash
./build/network_reachability models/network/train_gate train.in gate.down
```

```
Goal is reachable
```

The relevant code (see `network_reachability.cpp`):

```cpp
const auto automata = TARZAN::parseTimedAutomataFromFolder(folder); // one TA per .txt file, alphabetical order
const networkOfTA::RTSNetwork net(automata);
const auto &locationsToInt = net.getLocationsToInt();                // one map per automaton
std::vector<std::optional<int>> goal(automata.size(), std::nullopt);  // nullopt = any location
goal[i] = locationsToInt[i].at("in");                                 // i = index of the train
const auto res = net.forwardReachability(goal, BFS);
```

**Try it yourself:** make the train faster by changing the guard of `enter` in `train.txt`
from `(y, >, 2)` to `(y, >, 0)`, and check `train.in gate.up` again. The train can now enter
before the gate is down, so the configuration becomes reachable.

## B.5 Solving a Timed CLTLoc Game and drawing the winning strategy

A **timed arena** is a timed automaton whose locations belong either to the **controller**
(`player: c`) or to the **environment** (`player: e`). The controller wins if it can satisfy
a winning condition, written as a CLTLoc formula, whatever the environment does.

`models/game/arena.txt` is a small arena, and `models/game/winning_condition.txt` contains

```
(DIAMOND ([goal],[(x, ==, 1)]))
```

which means: *eventually reach location `goal` with clock `x` equal to 1*.

**Step 1.** Solve the game and save the winning strategy graph:

```bash
./build/timed_game models/game/arena.txt models/game/winning_condition.txt strategy.dot
```

```
...
VICTORY
...
Result: the CONTROLLER wins.
Strategy graph written to strategy.dot
```

**Step 2.** Draw the strategy graph:

```bash
dot -Tpdf strategy.dot -o strategy.pdf
```

Copy `strategy.pdf` to the host to view it (on the host:
`docker cp tarzan:/root/tarzan_example_project/strategy.pdf .`).

Other operators you can use in winning conditions are `BOX` (always), `DIAMOND` (eventually)
and `UNTIL`. For example, `(BOX ([q0, q1, q2, goal],[]))` means *always stay in these
locations*. More arenas and formulae are in `/TARZAN/TARZAN/examples/games/` and
`/TARZAN/TARZAN/benchmarks_games/models/`.

## B.6 Writing your own program from scratch

**Step 1.** Create a new project, starting from the example:

```bash
cp -r /root/tarzan_example_project /root/my_project
cd /root/my_project
rm -rf build
```

**Step 2.** Write your model in `models/`, e.g. `models/ta/my_model.txt`
(see [B.7](#b7-liana-cheat-sheet-the-modeling-language)).

**Step 3.** Write your program, e.g. `my_analysis.cpp`:

```cpp
#include <iostream>

#include "TARZAN/headers/library.h"
#include "TARZAN/regions/RTS.h"

int main()
{
    const auto automaton = TARZAN::parseTimedAutomaton("models/ta/my_model.txt");
    const region::RTS rts(automaton);

    const int goal = rts.getLocationsToInt().at("MyTargetLocation");
    (void) rts.forwardReachability(goal, DFS);    // prints the result and ends the program
}
```

**Step 4.** Add it to `CMakeLists.txt`, in the list of programs:

```cmake
foreach (program ta_reachability network_reachability timed_game my_analysis)
```

**Step 5.** Build and run:

```bash
cmake -S . -B build && cmake --build build
./build/my_analysis
```

Any CMake project can use TARZAN with:

```cmake
find_package(TARZAN REQUIRED)
target_link_libraries(<your_target> PRIVATE TARZAN::TARZAN)
```

More example programs that call the API:
`/TARZAN/TARZAN/benchmarks/benchmark_executables/*.cpp` (single TA and networks),
`/TARZAN/TARZAN/benchmarks_games/games_executables/*/*.cpp` (Timed CLTLoc Games) and
`/TARZAN/TARZAN/testing/` (backward reachability, among others).
The full API documentation is at <https://andreamanini98.github.io/TARZAN/>.

## B.7 Liana cheat sheet (the modeling language)

The complete grammar is in the comments at the top of `/TARZAN/TARZAN/parser/ast.h`.

**Timed Automaton**

```
create automaton <name>
{
    clocks      { x, y; }                       // may be empty: clocks { }
    actions     { a, b, c; }
    integers    { i, j; }                       // optional, initialized to 0
    locations
    {
        l0 <ini: T>,                            // initial location
        l1 <ini: F, inv: [(x, <=, 5)]>,         // invariant
        l2 <urg: T>,                            // urgent location (or com: T for committed)
        l3 <>;
    }
    transitions
    {
        // (source, action, [guard], [clocks to reset], target)
        (l0, a, [(x, >=, 1), (y, <, 3)], [x], l1),
        (l1, b, [], [], l2),
        // optional: a Boolean condition on integers and integer assignments
        (l2, c, [(x, ==, 2)], i < 3, [y], [i = i + 1], l3);
    }
}
```

- Clock constraints have the form `(clock, op, constant)` with `op` one of
  `<`, `<=`, `==`, `>=`, `>`.
- **T** / **F** stand for true / false. They can only be used in location attributes
  (`ini`, `urg`, `com`), not in the Boolean conditions of transitions.
- The `//` comments in these examples are explanations for this guide only: Liana has no
  comments, so remove them before parsing. Spaces and line breaks are free.
- In Boolean conditions, the left-hand side of a comparison cannot start with `(`: write
  `1 == (i + 1)` or `i + 1 == 1` rather than `(i + 1) == 1`.

**Networks of TA.** Put one automaton per `.txt` file in the same folder. Automata
synchronize on actions with the same name: `a!` (send) with `a?` (receive), and `a!!` / `a??`
for broadcast. Append `::symm<N>` to the automaton name (e.g.
`create automaton P::symm<1>`) to enable symmetry reduction among automata of the same group.

**Timed Arena** (for games): like an automaton, with `arena` instead of `automaton` and each
location owned by a player (`c` = controller, `e` = environment):

```
create arena <name>
{
    clocks { x; }
    actions { a, b; }
    locations
    {
        q0   <player: c, <ini: T>>,
        q1   <player: e, <ini: F, inv: [(x, <=, 2)]>>,
        goal <player: c, <ini: F>>;
    }
    transitions
    {
        (q0, a, [(x, >=, 1)], [x], q1),
        (q1, b, [(x, ==, 1)], [],  goal);
    }
}
```

**CLTLoc winning conditions** (one formula per file):

```
(DIAMOND ([goal],[(x, ==, 1)]))          // eventually: in goal with x == 1
(BOX ([q0, q1, goal],[]))                // always: in one of these locations
(([q0],[]) UNTIL ([goal],[]))            // q0 until goal
```

A pure formula `[locations],[clock constraints]` holds when the current location is one of
`locations` and all `clock constraints` are true. Several pure formulae can be combined with
`||`.

---

## References

- TARZAN GitHub repository: <https://github.com/andreamanini98/TARZAN>
- TARZAN wiki (tutorials on the library and on Liana): <https://github.com/andreamanini98/TARZAN/wiki>
- TARZAN API documentation: <https://andreamanini98.github.io/TARZAN/>
- TChecker: <https://github.com/ticktac-project/tchecker>

Publications:

- A. Manini, M. Rossi, and P. San Pietro, "TARZAN: A Region-Based Library for Forward and
  Backward Reachability of Timed Automata (Extended Version)", arXiv:2602.15435 [cs.FL], 2026.
- A. Manini, M. Rossi, and P. San Pietro, "TARZAN: A Region-Based Library for Forward and
  Backward Reachability of Timed Automata", FORTE 2026, Springer, pp. 161-178,
  DOI: 10.1007/978-3-032-28187-6_10.
- A. Manini, M. Rossi, and P. San Pietro, "Timed Games Under Environmental Interference with
  Real-Time Objectives", TASE, Springer, pp. 343-349, DOI: 10.1007/978-3-032-30693-7_22.
- A. Manini, M. Rossi, and P. San Pietro, "Timed Games Under Environmental Interference with
  Real-Time Objectives", arXiv:2611.06450 [cs.LO], 2026.