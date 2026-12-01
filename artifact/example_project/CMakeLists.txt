# Example CMake project that uses the installed TARZAN library.
#
# Build it with:
#   cmake -S . -B build
#   cmake --build build
#
# Then run, for instance:
#   ./build/ta_reachability      models/ta/coffee_machine.txt Goal
#   ./build/network_reachability models/network/train_gate train.in gate.up
#   ./build/timed_game           models/game/arena.txt models/game/winning_condition.txt strategy.dot

cmake_minimum_required(VERSION 3.22)

project(tarzan_examples LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Same optimization level used by TARZAN.
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -O3")

# TARZAN is installed in /usr/local, which is searched by default.
find_package(TARZAN REQUIRED)

# One executable per .cpp file: add a new .cpp file here to create a new program.
foreach (program ta_reachability network_reachability timed_game)
    add_executable(${program} ${program}.cpp)
    target_link_libraries(${program} PRIVATE TARZAN::TARZAN)
endforeach ()
