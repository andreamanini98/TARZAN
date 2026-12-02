#include <iostream>

#include "TARZAN/parser/ast.h"
#include "TARZAN/headers/library.h"
#include "TARZAN/regions/RTSArena.h"

static exploration_approach getReachabilityApproach(const int argc, char* argv[])
{
    // Selecting the reachability approach according to the flag argument "forward_reachability=true/false"
    exploration_approach reachabilityApproach = BACKWARD;

    if (argc >= 3 && argv[3] != nullptr)
    {
        std::cout << "\nAdditional parameters inserted." << std::endl;
        std::exit(EXIT_FAILURE);
    }

    if (argc >= 2 && std::string(argv[1]) == "--forward_reachability")
    {
        auto param = (argv[2] != nullptr) ? std::string(argv[2]) : "error";

        if (param == "true")
        {
            reachabilityApproach = FORWARD;
        }
        else
        {
            if (param == "false")
                reachabilityApproach = BACKWARD;
            else
            {
                std::cout << "\nReachability approach is undefined." << std::endl;
                std::exit(EXIT_FAILURE);
            }
        }
    }
    else
    {
        if (argc >= 2)
        {
            std::cout << "\nReachability approach parameter is misspelled." << std::endl;
            std::exit(EXIT_FAILURE);
        }
    }
    return reachabilityApproach;
}


int main(const int argc, char* argv[])
{
    // An interrupt state (before calling the doctor) is unreachable.
    // This is LOSING, meaning that Tbot cannot enforce reaching the interrupt state: it needs the intervention of humans.
    // In the paper, you can cite ethical decisions such as "the robot cannot take critical decisions unless a human approves".

    const std::string arenaName = "med_app.txt";
    const std::string formulaName = "q_int_unreachable.txt";

    const std::string formulaPath = "../../../../TARZAN/benchmarks_games/models/med_app/winning_conditions/" + formulaName;
    const cltloc::ast::generalCLTLocFormula phi = TARZAN::parseGeneralCLTLocFormula(formulaPath);

    const std::string arenaPath = "../../../../TARZAN/benchmarks_games/models/med_app/arena/" + arenaName;
    const timed_automaton::ast::timedArena arena = TARZAN::parseTimedArena(arenaPath);

    if (region::RTSArena rts(arena, phi, false); rts.solveTimedCLTLocGame(phi, getReachabilityApproach(argc, argv)))
        std::cout << "-----" << std::endl;
    else
        std::cout << "----- " << std::endl;

    return 0;
}
