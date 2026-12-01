// Solving a Timed CLTLoc Game on a Timed Arena with a CLTLoc winning condition.
//
// Usage: timed_game <arena.txt> <winning_condition.txt> [<strategy_graph.dot>]
// Example: ./build/timed_game models/game/arena.txt models/game/winning_condition.txt strategy.dot
//
// The program parses a Timed Arena (locations owned by the controller 'c' or by the
// environment 'e') and a CLTLoc formula, and decides whether the controller has a
// strategy that satisfies the formula whatever the environment does.
// If the controller wins and a .dot path is given, the winning strategy graph is
// written to that file (render it with: dot -Tpdf strategy.dot -o strategy.pdf).

#include <cstdlib>
#include <iostream>
#include <string>

#include "TARZAN/headers/library.h"
#include "TARZAN/parser/ast.h"
#include "TARZAN/regions/RTSArena.h"


int main(const int argc, char *argv[])
{
    if (argc != 3 && argc != 4)
    {
        std::cerr << "Usage: " << argv[0] << " <arena.txt> <winning_condition.txt> [<strategy_graph.dot>]" << std::endl;
        return EXIT_FAILURE;
    }

    const std::string arenaPath = argv[1];
    const std::string formulaPath = argv[2];

    // 1. Parse the arena and the CLTLoc winning condition.
    const timed_automaton::ast::timedArena arena = TARZAN::parseTimedArena(arenaPath);
    const cltloc::ast::generalCLTLocFormula phi = TARZAN::parseGeneralCLTLocFormula(formulaPath);

    std::cout << "Winning condition: " << phi.to_string() << "\n" << std::endl;

    // 2. Solve the game (the last argument disables the strategy graph computation).
    region::RTSArena game(arena, phi, false);
    const bool controllerWins = game.solveTimedCLTLocGame(phi);

    std::cout << "\nResult: the " << (controllerWins ? "CONTROLLER" : "ENVIRONMENT") << " wins." << std::endl;

    // 3. Optionally synthesize the winning strategy graph and save it in .dot format.
    if (argc == 4)
    {
        if (!controllerWins)
        {
            std::cout << "No winning strategy for the controller: no strategy graph to save." << std::endl;
            return EXIT_SUCCESS;
        }

        const std::string dotPath = argv[3];
        region::RTSArena strategyGame(arena, phi, true);
        strategyGame.strategyGraphToDot(dotPath, phi);
        std::cout << "Strategy graph written to " << dotPath << std::endl;
    }

    return EXIT_SUCCESS;
}
