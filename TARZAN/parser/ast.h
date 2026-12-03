#ifndef AST_H
#define AST_H

#include "enums/arithmetic_enum.h"
#include "enums/boolean_op_enum.h"
#include "enums/comparison_op_enum.h"
#include "enums/input_output_action_enum.h"
#include "enums/players_enum.h"
#include "enums/cltloc_op_enum.h"
#include "enums/conjunction_type_enum.h"

#include <vector>
#include <map>
#include <ranges>
#include <absl/container/flat_hash_set.h>


#include <boost/variant.hpp>
#include "absl/container/flat_hash_map.h"
#include "absl/container/btree_map.h"
#include <boost/spirit/home/x3/support/ast/variant.hpp>

#include "TARZAN/utilities/hash_utilities.h"

// TODO: avoid code duplication (if possible).


// The following is the grammar for the Liana DSL used to create Timed Automata.
// Whether the actions are input or output actions must be specified only in the transitions.
// T and F are syntax sugar for true and false.
// Tokens can be separated by any whitespace (spaces, tabs, newlines); comments are not supported.
// Integer variables in Timed Automata are automatically initialized to 0.
// To overcome this, a transition can be added to initialize them in the Timed Automaton itself.
// Boolean constants (T, F, true, false) can only be used in location attributes (ini, urg, com),
// not in the boolean conditions of transitions.
// The left-hand side of a comparison cannot start with a parenthesis (it is read as the start of a
// parenthesized boolean expression): write, e.g., 1 == (i + 1) or i + 1 == 1 instead of (i + 1) == 1.
// Up to now, we do not deal with parentheses precedence in cltloc formulae.
//
//
// The following is the grammar of timed automata and timed arenas:
//
//  <automaton> -> 'create' 'automaton' <literal> (eps | <symm_rule>)
//                 '{'
//                 'clocks'          '{' (eps | <literal> (, <literal>)* ';') '}'
//                 'actions'         '{' <literal> (, <literal>)* ';' '}'
//                 (eps | 'integers' '{' <literal> (, <literal>)* ';' '}')
//                 'locations'       '{' <locations_rule> '}'
//                 'transitions'     '{' <transition_rule> (, <transition_rule>)* ';' '}'
//                 '}'
//
//  <arena> -> 'create' 'arena' <literal> (eps | <symm_rule>)
//             '{'
//             'clocks'          '{' (eps | <literal> (, <literal>)* ';') '}'
//             'actions'         '{' <literal> (, <literal>)* ';' '}'
//             (eps | 'integers' '{' <literal> (, <literal>)* ';' '}')
//             'locations'       '{' <arena_locations_rule> '}'
//             'transitions'     '{' <transition_rule> (, <transition_rule>)* ';' '}'
//             '}'
//
//  <symm_rule> -> '::' 'symm' '<' <int> '>'
//
//  <locations_rule> -> <loc_rule> (, <loc_rule>)* ';'
//
//  <loc_rule> -> <literal> <loc_content_rule>
//
//  <arena_locations_rule> -> <arena_loc_rule> (, <arena_loc_rule>)* ';'
//
//  <arena_loc_rule> -> <literal> <arena_loc_content_rule>
//
//  <arena_loc_content_rule> -> '<' 'player' ':' <player> ',' <loc_content_rule> '>'
//
//  <player> -> 'c' | 'e'
//
//  <loc_content_rule> -> '<' (eps | <ini> | <urg_com> | <inv> | <ini> ',' <urg_com> | <ini> ',' <inv> | <urg_com> ',' <inv> | <ini> ',' <urg_com> ',' <inv>) '>'
//
//  <ini> -> 'ini' ':' <bool>
//
//  <urg_com> -> <urg> | <com>
//
//  <urg> -> 'urg' ':' <bool>
//
//  <com> -> 'com' ':' <bool>
//
//  <inv> -> 'inv' ':' '[' <clock_constraint_rule> (, <clock_constraint_rule>)* ']'
//
//  <bool> -> 'T' | 'F' | 'true' | 'false'
//
//  <transition_rule> -> '('
//                       <literal> ','
//                       <actions_rule> ','
//                       <guard_rule> ','
//                       (eps | <boolean_expr> ',')
//                       '[' (eps | <literal> (',' <literal>)*) ']' ','
//                       (eps | '[' <assignment_expr> (',' <assignment_expr>)* ']' ',')
//                       <literal>
//                       ')'
//
//  <guard_rule> -> '[' (eps | <clock_constraint_rule> (, <clock_constraint_rule>)*) ']'
//
//  <actions_rule> -> <literal> (eps | <input_output_action>)
//
//  <input_output_action> -> '!' | '?' | '!!' | '??'
//
//  <clock_constraint_rule> -> '(' <literal> ',' <comparison_operator> ',' <int> ')'
//
//  <comparison_operator> -> '<' | '<=' | '==' | '>=' | '>'
//
//  <int> -> (eps | '+' | '-') ('0..9')+
//
//  <literal> -> ('a..z' | 'A..Z' | '0..9' | '_' )+
//
//
// The following is the grammar of expressions:
//
//  <assignment_expr> -> <variable> '=' <arithmetic_expr>
//
//  <arithmetic_expr> -> <additive_expr>
//
//  <additive_expr> -> <multiplicative_expr> (<add_op> <multiplicative_expr>)*
//
//  <multiplicative_expr> -> <primary_expr> (<mult_op> <primary_expr>)*
//
//  <primary_expr> -> <int> | <variable> | '(' <additive_expr> ')'
//
//  <variable> -> <literal>
//
//  <add_op> -> '+' | '-'
//
//  <mult_op> -> '*' | '/'
//
//  <boolean_expr> -> <boolean_or_expr>
//
//  <boolean_or_expr> -> <boolean_and_expr> (<or_op> <boolean_and_expr>)*
//
//  <boolean_and_expr> -> <boolean_term> (<and_op> <boolean_term>)*
//
//  <boolean_term> -> '(' <boolean_or_expr> ')' | <comparison_expr>
//
//  <comparison_expr> -> <comparison_lhs> <comparison_operator> <arithmetic_expr>
//
//  <comparison_lhs> -> (<int> | <variable>) (<mult_op> <primary_expr>)* (<add_op> <multiplicative_expr>)*
//
//  <or_op> -> '||'
//
//  <and_op> -> '&&'
//
//
// The following is the grammar of CLTLoc formulae:
//
//  <general_cltloc_formula> -> '(' (<unary_cltloc_formula> | <binary_cltloc_formula> | <pure_cltloc_formula>) ')'
//
//  <unary_cltloc_formula> -> <unary_cltloc_op> (eps | '^' <int>) <general_cltloc_formula>
//
//  <binary_cltloc_formula> -> <general_cltloc_formula> <binary_cltloc_op> <general_cltloc_formula>
//
//  <pure_cltloc_formula> -> <pure_disjunct> ('||' <pure_disjunct>)*
//
//  <pure_disjunct> -> '[' (eps | <literal> (, <literal>)*) ']' ',' '[' (eps | <clock_constraint_rule> (, <clock_constraint_rule>)*) ']'
//
//  <unary_cltloc_op> -> 'BOX' | 'DIAMOND' | 'NEXT'
//
//  <binary_cltloc_op> -> 'UNTIL'
//
//  <conjunction_of_formulae> -> <conjunction_type> <general_cltloc_formula> (<and_op> <general_cltloc_formula>)*
//
//  <conjunction_type> -> 'AND_GENERAL' | 'AND_NEXT' | 'NESTED_UNTIL'


// Reference examples for expression parser:
// https://wandbox.org/permlink/YlVEPhgKPNMiKADh
// https://www.boost.org/doc/libs/1_67_0/libs/spirit/example/x3/rexpr/rexpr_min/rexpr.cpp
namespace expr::ast
{
    /// A variable appearing in an expression. It only consists of its name.
    struct variable
    {
        std::string name;
    };


    // Forward declaring this struct so that it can be used in the structs below.
    struct binaryExpr;


    /// An arithmetic expression which can contain integers and variables.
    struct arithmeticExpr
    {
        // The forward_ast enables the recursive definition of this ast.
        boost::variant<int, variable, boost::spirit::x3::forward_ast<binaryExpr>> value;


        // Implicit conversions, needed since we directly synthesize variables in the grammar.
        arithmeticExpr() = default;

        // NOLINTNEXTLINE(google-explicit-constructor)
        arithmeticExpr(int v) : value(v) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        arithmeticExpr(variable v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        arithmeticExpr(boost::spirit::x3::forward_ast<binaryExpr> v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        arithmeticExpr(binaryExpr const &v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        arithmeticExpr(binaryExpr &&v);


        /**
         * @brief Evaluates an arithmetic expression given a variable context.
         *
         * @param variables a map from variables to their integer values.
         * @return the integer result of the evaluation.
         *
         * @throws std::runtime_error if a variable is not found or division by zero occurs.
         */
        [[nodiscard]] int evaluate(const absl::btree_map<std::string, int> &variables) const;


        [[nodiscard]] std::string to_string() const;
    };


    /// A binary expression. We do not need to adapt this nor define a grammar for it, since we directly generate it with semantic actions.
    struct binaryExpr
    {
        arithmeticExpr left_expr;
        arithmetic_op op;
        arithmeticExpr right_expr;


        [[nodiscard]] std::string to_string() const;
    };


    // Implementing the deferred constructors after binaryExpr is complete.
    // Needed to break circular dependencies at compile time, as it happens, for example, when declaring a constructor of arithmeticExpr passing a binaryExpr.
    inline arithmeticExpr::arithmeticExpr(binaryExpr const &v) : value(boost::spirit::x3::forward_ast(v)) {}
    inline arithmeticExpr::arithmeticExpr(binaryExpr &&v) : value(boost::spirit::x3::forward_ast(std::move(v))) {}


    /// An assignment expression.
    struct assignmentExpr
    {
        variable lhs;
        arithmeticExpr rhs;


        /**
         * @brief Evaluates an assignment expression and updates the variable context.
         *
         * @param variables a map from variables to their integer values (is updated in the function).
         *
         * @throws std::runtime_error if evaluation fails.
         */
        void evaluate(absl::btree_map<std::string, int> &variables) const;


        [[nodiscard]] std::string to_string() const;
    };


    /// A comparison expression between arithmetic expressions.
    struct comparisonExpr
    {
        arithmeticExpr left_expr;
        comparison_op op;
        arithmeticExpr right_expr;


        /**
         * @brief Evaluates a comparison expression.
         *
         * @param variables a map from variables to their integer values.
         * @return the result of the comparison.
         *
         * @throws std::runtime_error if evaluation fails.
         */
        [[nodiscard]] bool evaluate(const absl::btree_map<std::string, int> &variables) const;


        [[nodiscard]] std::string to_string() const;
    };


    // Forward declaring this struct so that it can be used in the structs below.
    struct booleanBinaryExpr;


    /// A boolean expression which can contain booleans and comparison expressions.
    struct booleanExpr
    {
        boost::variant<bool, comparisonExpr, boost::spirit::x3::forward_ast<booleanBinaryExpr>> value;


        // Implicit constructors
        booleanExpr() = default;

        // NOLINTNEXTLINE(google-explicit-constructor)
        booleanExpr(bool v) : value(v) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        booleanExpr(comparisonExpr v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        booleanExpr(boost::spirit::x3::forward_ast<booleanBinaryExpr> v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        booleanExpr(booleanBinaryExpr const &v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        booleanExpr(booleanBinaryExpr &&v);


        /**
         * @brief Evaluates a boolean expression.
         *
         * @param variables a map from variables to their integer values.
         * @return the boolean value of the expression.
         *
         * @throws std::runtime_error if evaluation fails.
         */
        [[nodiscard]] bool evaluate(const absl::btree_map<std::string, int> &variables) const;


        [[nodiscard]] std::string to_string() const;
    };


    /// A boolean binary expression.
    struct booleanBinaryExpr
    {
        booleanExpr left_expr;
        boolean_op op;
        booleanExpr right_expr;

        [[nodiscard]] std::string to_string() const;
    };


    // Implementing the deferred constructors after booleanBinaryExpr is complete.
    // Needed to break circular dependencies at compile time, as it happens, for example, when declaring a constructor of booleanExpr passing a booleanBinaryExpr.
    inline booleanExpr::booleanExpr(booleanBinaryExpr const &v) : value(boost::spirit::x3::forward_ast(v)) {}
    inline booleanExpr::booleanExpr(booleanBinaryExpr &&v) : value(boost::spirit::x3::forward_ast(std::move(v))) {}
}


// Forward declaring this namespace, as it is required in the timed_automaton namespace below.
namespace cltloc::ast
{
    struct generalCLTLocFormula;
    struct conjunctionOfFormulae;
}


namespace timed_automaton::ast
{
    struct clockConstraint
    {
        std::string clock;
        comparison_op constraintOperator;
        int comparingConstant;


        /**
         * @brief Computes the satisfiability of a clock constraint.
         *
         * @param clockValue the integer value of the constraint's clock.
         * @param isFractionalPartGreaterThanZero true if the clock has a fractional part that is greater than zero, false otherwise.
         * @return true if the constraint is satisfied, false otherwise.
         */
        [[nodiscard]] bool isSatisfied(int clockValue, bool isFractionalPartGreaterThanZero) const;


        [[nodiscard]] std::string getClockName() const { return clock; }


        [[nodiscard]] std::string to_string() const;


        // Needed since we introduced a transition hash.
        bool operator==(const clockConstraint &other) const
        {
            return clock == other.clock && constraintOperator == other.constraintOperator && comparingConstant == other.comparingConstant;
        }
    };


    struct locationContent
    {
        bool isInitial;
        bool isUrgent;
        bool isCommitted;
        std::vector<clockConstraint> invariant;


        [[nodiscard]] std::string to_string() const;
    };


    // Defining an action such that it can also handle the case of being an input or an output action in a network of TA.
    using act = std::pair<std::string, std::optional<in_out_act>>;


    struct transition
    {
        std::string startingLocation;
        act action;
        std::vector<clockConstraint> clockGuard;
        std::optional<expr::ast::booleanExpr> integerGuard;
        std::vector<std::string> clocksToReset;
        std::vector<expr::ast::assignmentExpr> integerAssignments;
        std::string targetLocation;


        /**
         * @brief Computes the satisfiability of a transition's guard.
         *
         * @param clockValuation the current clock valuation (integer values and a boolean denoting whether the fractional part is greater than zero).
         * @param clocksIndices the indices of the clocks as they appear in the clocks vector of a Timed Automaton.
         * @param variables a map from variables to their integer values.
         * @param skipResetClocks if true, the satisfaction check does not consider all reset clocks in the transition.
         * @return true if the guard is satisfied, false otherwise.
         *
         * @attention Works only if the guard is a conjunction of clock constraints, where a clock constraint is (x ~ c), with ~ in {<, <=, =, >=, >}.
         */
        [[nodiscard]] bool isTransitionSatisfied(const std::vector<std::pair<int, bool>> &clockValuation,
                                                 const std::unordered_map<std::string, int> &clocksIndices,
                                                 const absl::btree_map<std::string, int> &variables,
                                                 bool skipResetClocks) const;


        /**
         * @brief Computes the satisfiability of a transition's guard.
         *
         * @param clockValuation the current clock valuation (integer values and a boolean denoting whether the fractional part is greater than zero).
         * @param clocksIndices the indices of the clocks as they appear in the clocks vector of a Timed Automaton.
         * @param variables a map from variables to their integer values.
         * @return true if the guard is satisfied, false otherwise.
         *
         * @attention Works only if the guard is a conjunction of clock constraints, where a clock constraint is (x ~ c), with ~ in {<, <=, =, >=, >}.
         */
        [[nodiscard]] bool isTransitionSatisfied(const std::vector<std::pair<int, bool>> &clockValuation,
                                                 const std::unordered_map<std::string, int> &clocksIndices,
                                                 const absl::btree_map<std::string, int> &variables) const;


        [[nodiscard]] std::string to_string() const;


        // Needed since we introduced a transition hash.
        bool operator==(const transition &other) const
        {
            const auto intGuardStr = [](const std::optional<expr::ast::booleanExpr> &g) {
                return g.has_value() ? g->to_string() : "";
            };

            const auto assignmentsStr = [](const std::vector<expr::ast::assignmentExpr> &a) {
                std::string s;
                for (const auto &e: a)
                    s += e.to_string();
                return s;
            };

            return startingLocation == other.startingLocation &&
                   targetLocation == other.targetLocation &&
                   action == other.action &&
                   clockGuard == other.clockGuard &&
                   clocksToReset == other.clocksToReset &&
                   intGuardStr(integerGuard) == intGuardStr(other.integerGuard) &&
                   assignmentsStr(integerAssignments) == assignmentsStr(other.integerAssignments);
        }
    };


    /// Hash function for transition.
    struct transitionHash
    {
        std::size_t operator()(const transition &tr) const
        {
            std::size_t seed = 0;

            // Hash start and target locations.
            hash_combine(seed, tr.startingLocation);
            hash_combine(seed, tr.targetLocation);

            // Hash action name and optional synchronization.
            hash_combine(seed, tr.action.first);
            if (tr.action.second.has_value())
                hash_combine(seed, static_cast<int>(tr.action.second.value()));

            // Hash clock guard.
            hash_combine(seed, tr.clockGuard.size());
            for (const auto &[clock, constraintOperator, comparingConstant]: tr.clockGuard)
            {
                hash_combine(seed, clock);
                hash_combine(seed, static_cast<int>(constraintOperator));
                hash_combine(seed, comparingConstant);
            }

            // Hash clocks to reset.
            hash_combine(seed, tr.clocksToReset.size());
            for (const auto &c: tr.clocksToReset)
                hash_combine(seed, c);

            return seed;
        }
    };


    // Defining the map to hold Timed Automata locations.
    using loc_pair = std::pair<std::string, locationContent>;
    using loc_map = std::unordered_map<std::string, locationContent>;


    struct timedAutomaton
    {
        std::string name;
        std::optional<int> symmetryGroup;
        std::vector<std::string> clocks;
        std::vector<std::string> actions;
        std::vector<std::string> integerVariables;
        loc_map locations;
        std::vector<transition> transitions;


        /**
         * @return an int representing the maximum constant appearing in the Timed Automaton.
         */
        [[nodiscard]] int getMaxConstant() const;


        /**
         * @brief Computes the maximum constant appearing in a Timed Automaton for each clock.
         *
         * @param clocksIndices a map from clock names to their index in the clocks vector.
         * @return a vector containing in position i the maximum constant of the i-th clock, where the index i of the clock is given by clockIndices.
         *
         * @warning Clocks that are not used in guards nor in invariants are assigned 0 as their maximum constant.
         *          If a global timer must be declared, please add an artificial constraint in the automaton such that the clock can assume that maximum constant.
         *          This can be done, for example, by inserting a clock constraint in which the constant is the one used in the reachability query.
         */
        [[nodiscard]] std::vector<int> getMaxConstants(const std::unordered_map<std::string, int> &clocksIndices) const;


        /**
         * @return true if the Timed Automaton has at least one urgent location, false otherwise.
         */
        [[nodiscard]] bool hasUrgentLocations() const;


        /**
         * @return true if the Timed Automaton has at least one committed location, false otherwise.
         */
        [[nodiscard]] bool hasCommittedLocations() const;


        /**
         * @return a std::unordered_map from clock names to their index in the clocks vector.
         *
         * @warning To be used at the beginning, right after parsing a Timed Automaton, since at the current time of development this is
         *          the only way we map clocks (saved as std::string) to integers.
         */
        [[nodiscard]] std::unordered_map<std::string, int> getClocksIndices() const;


        /**
         * @return a std::unordered_map from location names to integers.
         *
         * @warning To be used at the beginning, right after parsing a Timed Automaton, since at the current time of development this is
         *          the only way we map locations to integers.
         */
        [[nodiscard]] std::unordered_map<std::string, int> mapLocationsToInt() const;


        /**
         *
         * @return a std::unordered_map from integers to location names.
         *
         * @warning To be used at the beginning, right after parsing a Timed Automaton, since at the current time of development this is
         *          the only way we map integers to locations.
         */
        [[nodiscard]] std::unordered_map<int, std::string> mapIntToLocations() const;


        /**
         * @brief Returns the int indices of the initial locations given a mapping from location names to int values.
         *
         * @param locToIntMap the mapping from location names to int values.
         * @return a std::vector containing the indices of the initial locations.
         */
        [[nodiscard]] std::vector<int> getInitialLocations(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects transitions exiting from locations, grouping and indexing them.
         *
         * Each location must be treated as an integer. This way, the transitions exiting from such location can be easily
         * accessed through indexing the returned std::vector.
         * For example, if a region r0 is in location q = 2, then we can access the vector at index 2 (recall that q starts from 0) to get the
         * outgoing transitions from r0.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a std::vector of std::vector, where each inner vector contains the outgoing transitions from the location corresponding to an index.
         */
        [[nodiscard]] std::vector<std::vector<transition>> getOutTransitions(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects transitions entering into locations, grouping and indexing them.
         *
         * Each location must be treated as an integer. This way, the transitions entering such a location can be easily
         * accessed through indexing the returned std::vector.
         * For example, if a region r0 is in location q = 2, then we can access the vector at index 2 (recall that q starts from 0) to get the
         * outgoing transitions from r0.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a std::vector of std::vector, where each inner vector contains the ingoing transitions from the location corresponding to an index.
         */
        [[nodiscard]] std::vector<std::vector<transition>> getInTransitions(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects the invariants of the Timed Automaton.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a map from integers representing locations to invariants of each location.
         */
        [[nodiscard]] absl::flat_hash_map<int, std::vector<clockConstraint>> getInvariants(
            const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects the urgent locations.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a set of integers representing the urgent locations.
         */
        [[nodiscard]] absl::flat_hash_set<int> getUrgentLocations(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
        * @brief Collects the committed locations.
        *
        * @param locToIntMap a mapping from locations (represented by std::string) to int.
        * @return a set of integers representing the committed locations.
        */
        [[nodiscard]] absl::flat_hash_set<int> getCommittedLocations(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @return a map associating integer variables with their value.
         *
         * @warning The variables are initialized to 0. It is possible to initialize them by adding a transition to the Timed Automaton.
         */
        [[nodiscard]] absl::btree_map<std::string, int> getVariables() const;


        [[nodiscard]] std::string to_string() const;
    };


    // Defining the map to hold Timed Arenas locations.
    using arena_loc = std::pair<players_sym, locationContent>;
    using arena_loc_pair = std::pair<std::string, arena_loc>;
    using arena_loc_map = std::unordered_map<std::string, arena_loc>;


    struct timedArena
    {
        std::string name;
        std::optional<int> symmetryGroup;
        std::vector<std::string> clocks;
        std::vector<std::string> actions;
        std::vector<std::string> integerVariables;
        arena_loc_map locations;
        std::vector<transition> transitions;


        /**
         * @return an int representing the maximum constant appearing in the Timed Arena.
         */
        [[nodiscard]] int getMaxConstant() const;


        /**
         * @brief Computes the maximum constant appearing in a Timed Arena for each clock.
         *
         * @param clocksIndices a map from clock names to their index in the clocks vector.
         * @return a vector containing in position i the maximum constant of the i-th clock, where the index i of the clock is given by clockIndices.
         *
         * @warning Clocks that are not used in guards nor in invariants are assigned 0 as their maximum constant.
         *          If a global timer must be declared, please add an artificial constraint in the arena such that the clock can assume that maximum constant.
         *          This can be done, for example, by inserting a clock constraint in which the constant is the one used in the reachability query.
         */
        [[nodiscard]] std::vector<int> getMaxConstants(const std::unordered_map<std::string, int> &clocksIndices) const;


        /**
         * @brief Computes the maximum constant appearing in a Timed Arena for each clock, also considering a general CLTLoc formula.
         *
         * @param clocksIndices a map from clock names to their index in the clocks vector.
         * @param formula a general CLTLoc formula.
         * @return a vector containing in position i the maximum constant of the i-th clock, where the index i of the clock is given by clockIndices.
         *
         * @warning Clocks that are not used in guards nor in invariants are assigned 0 as their maximum constant.
         *          If a global timer must be declared, please add an artificial constraint in the arena such that the clock can assume that maximum constant.
         *          This can be done, for example, by inserting a clock constraint in which the constant is the one used in the reachability query.
         *          In this case, the maximum constant of these clocks may not be 0 due to the general CLTLoc formula.
         */
        [[nodiscard]] std::vector<int> getMaxConstants(const std::unordered_map<std::string, int> &clocksIndices,
                                                       const cltloc::ast::generalCLTLocFormula &formula) const;


        /**
         * @brief Computes the maximum constant appearing in a Timed Arena for each clock, also considering a conjunction of general CLTLoc formulae.
         *
         * @param clocksIndices a map from clock names to their index in the clocks vector.
         * @param conjunction a conjunction of general CLTLoc formulae.
         * @return a vector containing in position i the maximum constant of the i-th clock, where the index i of the clock is given by clockIndices.
         *
         * @warning Clocks that are not used in guards nor in invariants are assigned 0 as their maximum constant.
         *          If a global timer must be declared, please add an artificial constraint in the arena such that the clock can assume that maximum constant.
         *          This can be done, for example, by inserting a clock constraint in which the constant is the one used in the reachability query.
         *          In this case, the maximum constant of these clocks may not be 0 due to the general CLTLoc formula.
         *
         * @throws EmptyConjunctionOfFormulaeException if 'conjunction' has an empty formulae vector.
         */
        [[nodiscard]] std::vector<int> getMaxConstants(const std::unordered_map<std::string, int> &clocksIndices,
                                                       const cltloc::ast::conjunctionOfFormulae &conjunction) const;


        /**
         * @return true if the Timed Arena has at least one urgent location, false otherwise.
         */
        [[nodiscard]] bool hasUrgentLocations() const;


        /**
        * @return true if the Timed Arena has at least one committed location, false otherwise.
        */
        [[nodiscard]] bool hasCommittedLocations() const;


        /**
         * @return a std::unordered_map from clock names to their index in the clocks vector.
         *
         * @warning To be used at the beginning, right after parsing a Timed Arena, since at the current time of development this is
         *          the only way we map clocks (saved as std::string) to integers.
         */
        [[nodiscard]] std::unordered_map<std::string, int> getClocksIndices() const;


        /**
         * @return a std::unordered_map from location names to integers.
         *
         * @warning To be used at the beginning, right after parsing a Timed Arena, since at the current time of development this is
         *          the only way we map locations to integers.
         */
        [[nodiscard]] std::unordered_map<std::string, int> mapLocationsToInt() const;


        /**
         *
         * @return a std::unordered_map from integers to location names.
         *
         * @warning To be used at the beginning, right after parsing a Timed Arena, since at the current time of development this is
         *          the only way we map integers to locations.
         */
        [[nodiscard]] std::unordered_map<int, std::string> mapIntToLocations() const;


        /**
         * @brief Returns the int indices of the initial locations given a mapping from location names to int values.
         *
         * @param locToIntMap the mapping from location names to int values.
         * @return a std::vector containing the indices of the initial locations.
         */
        [[nodiscard]] std::vector<int> getInitialLocations(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects transitions exiting from locations, grouping and indexing them.
         *
         * Each location must be treated as an integer. This way, the transitions exiting from such location can be easily
         * accessed through indexing the returned std::vector.
         * For example, if a region r0 is in location q = 2, then we can access the vector at index 2 (recall that q starts from 0) to get the
         * outgoing transitions from r0.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a std::vector of std::vector, where each inner vector contains the outgoing transitions from the location corresponding to an index.
         */
        [[nodiscard]] std::vector<std::vector<transition>> getOutTransitions(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects transitions entering into locations, grouping and indexing them.
         *
         * Each location must be treated as an integer. This way, the transitions entering such a location can be easily
         * accessed through indexing the returned std::vector.
         * For example, if a region r0 is in location q = 2, then we can access the vector at index 2 (recall that q starts from 0) to get the
         * outgoing transitions from r0.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a std::vector of std::vector, where each inner vector contains the ingoing transitions from the location corresponding to an index.
         */
        [[nodiscard]] std::vector<std::vector<transition>> getInTransitions(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects the invariants of the Timed Automaton.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a map from integers representing locations to invariants of each location.
         */
        [[nodiscard]] absl::flat_hash_map<int, std::vector<clockConstraint>> getInvariants(
            const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @brief Collects the urgent locations.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a set of integers representing the urgent locations.
         */
        [[nodiscard]] absl::flat_hash_set<int> getUrgentLocations(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
        * @brief Collects the committed locations.
        *
        * @param locToIntMap a mapping from locations (represented by std::string) to int.
        * @return a set of integers representing the committed locations.
        */
        [[nodiscard]] absl::flat_hash_set<int> getCommittedLocations(const std::unordered_map<std::string, int> &locToIntMap) const;


        /**
         * @return a map associating integer variables with their value.
         *
         * @warning The variables are initialized to 0. It is possible to initialize them by adding a transition to the Timed Arena.
         */
        [[nodiscard]] absl::btree_map<std::string, int> getVariables() const;


        /**
         * @brief Maps locations to players in a given arena.
         *
         * Since locations are represented by integer values, this function is best suited to be used in algorithms directly working with regions,
         * as regions directly encode their location with an integer q.
         *
         * @param locToIntMap a mapping from locations (represented by std::string) to int.
         * @return a map from locations (represented by integers) to players (represented by char).
         *
         * @remark Arena-specific function!
         */
        [[nodiscard]] absl::flat_hash_map<int, players_sym> mapLocationsToPlayers(const std::unordered_map<std::string, int> &locToIntMap) const;


        [[nodiscard]] std::string to_string() const;
    };
}


/**
 * It is assumed that CLTLoc formulae only predicate over clocks of a given Timed Arena.
 * That is, despite in the paper we say that the clock sets of arenas and CLTLoc formulae may overlap, here we assume they are identical.
 * CLTLoc formulae are not required to predicate over every such clock but cannot predicate on clocks not declared in an arena.
 * In this case, the arena may contain clocks not appearing in guards nor resets, since they are used only in the formula's predicates.
 */
namespace cltloc::ast
{
    // Defining the data structure used to specify pure CLTLoc formulae, i.e., a Disjunctive Normal Form of locations and clock constraints.
    struct pureDisjunct
    {
        /// This represents a disjunction of predicates on locations (it makes no sense to define a conjunction of predicates on locations on a single arena).
        std::vector<std::string> locations;

        /// This represents a conjunction of clock constraints.
        std::vector<timed_automaton::ast::clockConstraint> clockConstraints;


        [[nodiscard]] std::string to_string() const;
    };


    /**
     * A pure CLTLoc formula is (up to now) a Disjunctive Normal Form of locations and clock constraints.
     *
     * @warning At least one disjunct must be specified.
     */
    struct pureCLTLocFormula
    {
        std::vector<pureDisjunct> disjuncts;


        [[nodiscard]] std::string to_string() const;
    };


    // Forward declaring this struct so that it can be used in the structs below.
    struct unaryCLTLocFormula;


    // Forward declaring this struct so that it can be used in the structs below.
    struct binaryCLTLocFormula;


    /// Up to now, a general CLTLoc formula is a nesting of until and box formulae (though for our current needs the nesting is not needed).
    struct generalCLTLocFormula
    {
        boost::variant<
            boost::spirit::x3::forward_ast<pureCLTLocFormula>,
            boost::spirit::x3::forward_ast<unaryCLTLocFormula>,
            boost::spirit::x3::forward_ast<binaryCLTLocFormula>> value;


        // Implicit constructors.
        generalCLTLocFormula() = default;

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(boost::spirit::x3::forward_ast<pureCLTLocFormula> v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(boost::spirit::x3::forward_ast<unaryCLTLocFormula> v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(boost::spirit::x3::forward_ast<binaryCLTLocFormula> v) : value(std::move(v)) {}

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(pureCLTLocFormula const &v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(pureCLTLocFormula &&v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(unaryCLTLocFormula const &v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(unaryCLTLocFormula &&v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(binaryCLTLocFormula const &v);

        // NOLINTNEXTLINE(google-explicit-constructor)
        generalCLTLocFormula(binaryCLTLocFormula &&v);


        [[nodiscard]] std::string to_string() const;
    };


    struct unaryCLTLocFormula
    {
        unary_cltloc_op op;
        /// Tells how many times op must be applied. If not specified, it is assumed to be 1.
        std::optional<int> applicationCount;
        generalCLTLocFormula rightFormula;


        [[nodiscard]] std::string to_string() const;
    };


    struct binaryCLTLocFormula
    {
        generalCLTLocFormula leftFormula;
        binary_cltloc_op op;
        generalCLTLocFormula rightFormula;


        [[nodiscard]] std::string to_string() const;
    };


    // Implementing the deferred constructors after unaryCLTLocFormula and binaryCLTLocFormula are complete.
    // Needed to break circular dependencies at compile time, as it happens, for example, when declaring a constructor of generalCLTLocFormula passing a unaryCLTLocFormula.
    inline generalCLTLocFormula::generalCLTLocFormula(pureCLTLocFormula const &v) : value(boost::spirit::x3::forward_ast(v)) {}
    inline generalCLTLocFormula::generalCLTLocFormula(pureCLTLocFormula &&v) : value(boost::spirit::x3::forward_ast(std::move(v))) {}
    inline generalCLTLocFormula::generalCLTLocFormula(unaryCLTLocFormula const &v) : value(boost::spirit::x3::forward_ast(v)) {}
    inline generalCLTLocFormula::generalCLTLocFormula(unaryCLTLocFormula &&v) : value(boost::spirit::x3::forward_ast(std::move(v))) {}
    inline generalCLTLocFormula::generalCLTLocFormula(binaryCLTLocFormula const &v) : value(boost::spirit::x3::forward_ast(v)) {}
    inline generalCLTLocFormula::generalCLTLocFormula(binaryCLTLocFormula &&v) : value(boost::spirit::x3::forward_ast(std::move(v))) {}


    struct conjunctionOfFormulae
    {
        conjunction_type type;
        /// This vector contains formulae to be considered in conjunction.
        std::vector<generalCLTLocFormula> formulae;


        [[nodiscard]] std::string to_string() const;

        [[nodiscard]] std::string separetor() const; 
    };
}


inline std::ostream &operator<<(std::ostream &os, const expr::ast::arithmeticExpr &a)
{
    return os << a.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const expr::ast::binaryExpr &b)
{
    return os << b.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const expr::ast::assignmentExpr &a)
{
    return os << a.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const expr::ast::comparisonExpr &c)
{
    return os << c.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const expr::ast::booleanExpr &b)
{
    return os << b.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const expr::ast::booleanBinaryExpr &b)
{
    return os << b.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const timed_automaton::ast::clockConstraint &g)
{
    return os << g.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const timed_automaton::ast::locationContent &l)
{
    return os << l.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const timed_automaton::ast::transition &t)
{
    return os << t.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const timed_automaton::ast::timedAutomaton &t)
{
    return os << t.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const timed_automaton::ast::timedArena &t)
{
    return os << t.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const cltloc::ast::pureCLTLocFormula &p)
{
    return os << p.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const cltloc::ast::unaryCLTLocFormula &u)
{
    return os << u.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const cltloc::ast::binaryCLTLocFormula &b)
{
    return os << b.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const cltloc::ast::generalCLTLocFormula &g)
{
    return os << g.to_string();
}


inline std::ostream &operator<<(std::ostream &os, const cltloc::ast::conjunctionOfFormulae &c)
{
    return os << c.to_string();
}

#endif //AST_H
