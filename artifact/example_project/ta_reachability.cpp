// Forward reachability on a single Timed Automaton.
//
// Usage: ta_reachability <automaton.txt> <target_location_name>
// Example: ./build/ta_reachability models/ta/coffee_machine.txt Goal
//
// The program parses a Timed Automaton written in the Liana DSL, builds its
// Region Transition System (RTS) and checks whether the location called
// <target_location_name> is reachable from the initial locations.

#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>

#include "TARZAN/headers/library.h"
#include "TARZAN/parser/ast.h"
#include "TARZAN/regions/RTS.h"
#include "TARZAN/regions/Region.h"


int main(const int argc, char *argv[])
{
    if (argc != 3)
    {
        std::cerr << "Usage: " << argv[0] << " <automaton.txt> <target_location_name>" << std::endl;
        return EXIT_FAILURE;
    }

    const std::string automatonPath = argv[1];
    const std::string targetLocation = argv[2];

    // 1. Parse the Timed Automaton.
    const timed_automaton::ast::timedAutomaton automaton = TARZAN::parseTimedAutomaton(automatonPath);
    std::cout << "Parsed automaton:\n" << automaton << std::endl;

    // 2. Build the Region Transition System.
    const region::RTS regionTransitionSystem(automaton);

    // 3. Retrieve the integer id of the target location from its name
    //    (same technique used in TARZAN/benchmarks/benchmark_executables/flower.cpp).
    const auto &locToIntMap = regionTransitionSystem.getLocationsToInt();

    if (!locToIntMap.contains(targetLocation))
    {
        std::cerr << "Error: location '" << targetLocation << "' does not exist. Available locations:";
        for (const auto &[name, id]: locToIntMap)
            std::cerr << " " << name;
        std::cerr << std::endl;
        return EXIT_FAILURE;
    }

    const int goal = locToIntMap.at(targetLocation);

    std::cout << "Checking whether location '" << targetLocation << "' is reachable...\n" << std::endl;

    // 4. Forward reachability (BFS or DFS exploration).
    //    It prints whether the goal is reachable, the number of explored regions and the time taken.
    //
    //    IMPORTANT: the installed libTARZAN.a is compiled with -DEARLY_EXIT (see CMakeLists.txt),
    //    so forwardReachability() terminates the program with std::quick_exit(EXIT_SUCCESS) right
    //    after printing its results. The code below is only reached when TARZAN is built without EARLY_EXIT
    //    (see "Note: EARLY_EXIT" in /root/README.md for how to install such a copy of TARZAN).
    const std::vector<region::Region> result = regionTransitionSystem.forwardReachability(goal, BFS);

    if (result.empty())
        std::cout << "Location '" << targetLocation << "' is NOT reachable." << std::endl;
    else
        std::cout << "Location '" << targetLocation << "' is reachable. Witness region:\n"
                  << result.front().toString() << std::endl;

    return EXIT_SUCCESS;
}
