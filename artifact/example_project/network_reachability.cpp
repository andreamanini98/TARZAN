// Forward reachability on a network of Timed Automata.
//
// Usage: network_reachability <folder> <automaton.location> [<automaton.location> ...]
// Example: ./build/network_reachability models/network/train_gate train.in gate.up
//
// The program parses every .txt file in <folder> (one Timed Automaton per file),
// builds the network Region Transition System and checks whether a state is reachable
// in which every listed automaton is in the given location at the same time.
// Automata that are not listed may be in any location.

#include <cstdlib>
#include <iostream>
#include <optional>
#include <string>
#include <vector>

#include "TARZAN/headers/library.h"
#include "TARZAN/parser/ast.h"
#include "TARZAN/regions/networkOfTA/RTSNetwork.h"


int main(const int argc, char *argv[])
{
    if (argc < 3)
    {
        std::cerr << "Usage: " << argv[0] << " <folder> <automaton.location> [<automaton.location> ...]" << std::endl;
        return EXIT_FAILURE;
    }

    const std::string folder = argv[1];

    // 1. Parse all automata in the folder (files are read in alphabetical order).
    const std::vector<timed_automaton::ast::timedAutomaton> automata = TARZAN::parseTimedAutomataFromFolder(folder);

    std::cout << "Network made of " << automata.size() << " automata:";
    for (const auto &ta: automata)
        std::cout << " " << ta.name;
    std::cout << "\n" << std::endl;

    // 2. Build the network Region Transition System.
    const networkOfTA::RTSNetwork net(automata);

    // 3. Build the target: one (optional) location per automaton.
    //    locationsToInt[i] maps the location names of the i-th automaton to their integer ids.
    const auto &locationsToInt = net.getLocationsToInt();
    std::vector<std::optional<int>> goal(automata.size(), std::nullopt);

    for (int arg = 2; arg < argc; arg++)
    {
        const std::string target = argv[arg];
        const auto dot = target.find('.');

        if (dot == std::string::npos)
        {
            std::cerr << "Error: '" << target << "' must have the form <automaton>.<location>" << std::endl;
            return EXIT_FAILURE;
        }

        const std::string automatonName = target.substr(0, dot);
        const std::string locationName = target.substr(dot + 1);

        bool found = false;
        for (size_t i = 0; i < automata.size(); i++)
        {
            if (automata[i].name != automatonName)
                continue;

            if (!locationsToInt[i].contains(locationName))
            {
                std::cerr << "Error: automaton '" << automatonName << "' has no location '" << locationName << "'" << std::endl;
                return EXIT_FAILURE;
            }

            goal[i] = locationsToInt[i].at(locationName);
            found = true;
        }

        if (!found)
        {
            std::cerr << "Error: no automaton called '" << automatonName << "' in " << folder << std::endl;
            return EXIT_FAILURE;
        }
    }

    std::cout << "Checking whether the target configuration is reachable...\n" << std::endl;

    // 4. Forward reachability. As for single automata, with the installed library (EARLY_EXIT)
    //    this call prints the result and then terminates the program.
    const auto result = net.forwardReachability(goal, BFS);

    std::cout << (result.empty() ? "Target NOT reachable." : "Target reachable.") << std::endl;

    return EXIT_SUCCESS;
}
