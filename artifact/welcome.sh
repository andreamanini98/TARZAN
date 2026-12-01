#!/bin/bash
# Welcome message shown when an interactive shell starts in the TARZAN container.

# Make sure the output directory tree expected by the TARZAN scripts and executables
# exists (it may be missing when an empty host directory is mounted on /TARZAN/output).
mkdir -p /TARZAN/output/{benchmark_tarzan_results,benchmark_tchecker_results,benchmark_uppaal_results,backwards_tarzan_results,games_tarzan_results,strategy_graphs,latex_results} 2>/dev/null

if [ -z "${TARZAN_WELCOME_SHOWN:-}" ]; then
    export TARZAN_WELCOME_SHOWN=1
    cat <<'BANNER'
==============================================================================
  Welcome to the TARZAN Artifact!
  (Timed Automata Region and Zone library for real-time systems ANalysis)
==============================================================================

  >>> START HERE: read the guide with   less /root/README.md   (q to quit) <<<

  It explains, step by step, how to reproduce the benchmarks and how to
  write and solve your own models.

  Guide ................. /root/README.md
  Example programs ...... /root/tarzan_example_project
  TARZAN sources ........ /TARZAN
  Executables ........... /TARZAN/executables
  Results ............... /TARZAN/output
  Installed library ..... /usr/local/include/TARZAN, /usr/local/lib/libTARZAN.a
  TChecker .............. /opt/tchecker/bin (tck-reach, ... on the PATH)

  Quick sanity check of the benchmarks (about 5 minutes):
    cd /TARZAN/TARZAN/benchmarks/benchmark_scripts
    ./run_all.sh 1 1 "" /opt/tchecker/bin/tck-reach    # Uppaal error is expected

  Quick start with the handmade examples:
    cd /root/tarzan_example_project && cmake -S . -B build && cmake --build build
    ./build/ta_reachability models/ta/coffee_machine.txt Goal
==============================================================================
BANNER
fi
