#!/bin/bash

# Script to generate the benchmark summary for forward reachability games in TARZAN.

echo "Benchmark Summary for forward reachability games is running."

NUM_RUNS="$1"

if  [[ ! "$NUM_RUNS" -gt 0 ]]; then
  echo ""
  echo "The number of runs to be performed is not specified!"
  echo "Usage example: $0 5 (Run 5 times)"
  exit 1
fi

echo "$NUM_RUNS"

./run_forward_reach_games_tests.sh $NUM_RUNS med_app_hybrid
./run_forward_reach_games_tests.sh $NUM_RUNS production_cell_hybrid
./run_forward_reach_games_tests.sh $NUM_RUNS shopping_stocks
./run_forward_reach_games_tests.sh $NUM_RUNS delivery_packaging
./run_forward_reach_games_tests.sh $NUM_RUNS production_cell_hybrid
./run_forward_reach_games_tests.sh $NUM_RUNS production_cell_cyclic
./run_forward_reach_games_tests.sh $NUM_RUNS ex_SITH_arena
./run_forward_reach_games_tests.sh $NUM_RUNS semantics_test
./run_forward_reach_games_tests.sh $NUM_RUNS strategies_test
./run_forward_reach_games_tests.sh $NUM_RUNS external_clocks_resets

echo ""
echo ""

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"

rm -rf "${PROJECT_ROOT}/output/forward_reachability_benchmark"
mkdir "${PROJECT_ROOT}/output/forward_reachability_benchmark"

./generate_forward_reach_benchmark.sh

echo ""
echo "Benchmark Summary saved in folder ${PROJECT_ROOT}/output/forward_reachability_benchmark!"
echo ""
echo "Stopping the benchmark generation"

echo "Producing the LaTeX Tables to represent the Result from Forward Reachability Games"
echo ""

python3 create_latex_tables_from_benchmark.py

echo ""
echo "Benchmark Summary Tables created!"
