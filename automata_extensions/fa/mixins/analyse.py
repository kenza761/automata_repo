"""Analysis operations for finite automata."""

from collections import deque
from collections.abc import Hashable, Iterable
from collections.abc import Set as AbstractSet
from typing import Any, TypeVar

from typing_extensions import Self

from automata.fa.fa import FA

StateT = TypeVar("StateT", bound=Hashable)


def _adjacency(automaton: FA) -> dict[Hashable, tuple[Hashable, ...]]:
    """Build a state graph, treating every non-null transition as an edge."""
    neighbors: dict[Hashable, list[Hashable]] = {
        state: [] for state in automaton.states
    }
    for source, target, _ in automaton.iter_transitions():
        neighbors[source].append(target)
    return {
        state: tuple(dict.fromkeys(targets))
        for state, targets in neighbors.items()
    }


def _reachable_from(
    graph: dict[Hashable, tuple[Hashable, ...]], start_state: Hashable
) -> frozenset[Hashable]:
    """Return all states reachable from a known graph node."""
    reached = {start_state}
    pending = deque([start_state])
    while pending:
        state = pending.popleft()
        for neighbor in graph[state]:
            if neighbor not in reached:
                reached.add(neighbor)
                pending.append(neighbor)
    return frozenset(reached)


def _validate_state(automaton: FA, state: Hashable) -> None:
    """Raise ValueError when state is not part of the automaton."""
    if state not in automaton.states:
        raise ValueError(f"{state!r} is not a state of this automaton")


def _useful_graph_states(automaton: FA) -> frozenset[Hashable]:
    """Return graph nodes lying on a path from initial to final."""
    graph = _adjacency(automaton)
    accessible = _reachable_from(graph, automaton.initial_state)
    reverse_graph: dict[Hashable, list[Hashable]] = {
        state: [] for state in automaton.states
    }
    for source, neighbors in graph.items():
        for target in neighbors:
            reverse_graph[target].append(source)
    reverse_graph_tuple = {
        state: tuple(neighbors) for state, neighbors in reverse_graph.items()
    }
    coaccessible: set[Hashable] = set()
    for final_state in automaton.final_states:
        coaccessible.update(_reachable_from(reverse_graph_tuple, final_state))
    return frozenset(accessible & coaccessible)


def _strongly_connected_components(
    graph: dict[Hashable, tuple[Hashable, ...]],
    states: AbstractSet[Hashable],
) -> tuple[frozenset[Hashable], ...]:
    """Return Tarjan strongly connected components for the selected nodes."""
    next_index = 0
    indices: dict[Hashable, int] = {}
    low_links: dict[Hashable, int] = {}
    stack: list[Hashable] = []
    on_stack: set[Hashable] = set()
    components: list[frozenset[Hashable]] = []

    def visit(state: Hashable) -> None:
        nonlocal next_index
        indices[state] = next_index
        low_links[state] = next_index
        next_index += 1
        stack.append(state)
        on_stack.add(state)

        for neighbor in graph[state]:
            if neighbor not in states:
                continue
            if neighbor not in indices:
                visit(neighbor)
                low_links[state] = min(low_links[state], low_links[neighbor])
            elif neighbor in on_stack:
                low_links[state] = min(low_links[state], indices[neighbor])

        if low_links[state] == indices[state]:
            component: set[Hashable] = set()
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.add(member)
                if member == state:
                    break
            components.append(frozenset(component))

    for state in states:
        if state not in indices:
            visit(state)
    return tuple(components)


def _has_consuming_cycle(automaton: FA, states: AbstractSet[Hashable]) -> bool:
    """Check for a useful SCC containing at least one non-epsilon edge."""
    graph = _adjacency(automaton)
    components = _strongly_connected_components(graph, states)
    component_by_state = {
        state: component_index
        for component_index, component in enumerate(components)
        for state in component
    }
    for source, target, symbol in automaton.iter_transitions():
        if (
            symbol != ""
            and source in component_by_state
            and component_by_state.get(source) == component_by_state.get(target)
        ):
            return True
    return False


def _example_dfa() -> FA:
    """Create the small DFA used by the method doctests."""
    from automata_extensions import ExtendedDFA

    return ExtendedDFA(
        states=frozenset({"q0", "q1", "dead", "away"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "q0": {"a": "q1", "b": "dead"},
            "q1": {"a": "q1", "b": "dead"},
            "dead": {"a": "dead", "b": "dead"},
            "away": {"a": "away", "b": "away"},
        },
        initial_state="q0",
        final_states=frozenset({"q1"}),
    )


def _example_nfa() -> FA:
    """Create the small NFA used by the trace doctest."""
    from automata_extensions import ExtendedNFA

    return ExtendedNFA(
        states=frozenset({"q0", "q1", "q2"}),
        input_symbols=frozenset({"a"}),
        transitions={
            "q0": {"": {"q1"}},
            "q1": {"a": {"q2"}},
            "q2": {"a": {"q2"}},
        },
        initial_state="q0",
        final_states=frozenset({"q2"}),
    )


class AnalyseMixin:
    """Mixin providing stateless graph and language analysis operations."""

    def dfs_iterative(self, start_state: StateT | None = None) -> tuple[StateT, ...]:
        """Traverse states depth-first using an explicit stack.

        Parameters
        ----------
        start_state : Hashable, optional
            Start state; defaults to the automaton's initial state.

        Returns
        -------
        tuple
            States in depth-first visitation order.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.3.

        Examples
        --------
        >>> len(_example_dfa().dfs_iterative())
        3
        """
        start = self.initial_state if start_state is None else start_state
        _validate_state(self, start)
        graph = _adjacency(self)
        visited: set[StateT] = set()
        order: list[StateT] = []
        pending = [start]
        while pending:
            state = pending.pop()
            if state in visited:
                continue
            visited.add(state)
            order.append(state)
            pending.extend(reversed(graph[state]))
        return tuple(order)

    def dfs_recursive(self, start_state: StateT | None = None) -> tuple[StateT, ...]:
        """Traverse states depth-first using recursive calls.

        Parameters
        ----------
        start_state : Hashable, optional
            Start state; defaults to the automaton's initial state.

        Returns
        -------
        tuple
            States in depth-first visitation order.

        Complexity
        ----------
        O(V + E) time and O(V) space, excluding the call stack limit.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.3.

        Examples
        --------
        >>> len(_example_dfa().dfs_recursive())
        3
        """
        start = self.initial_state if start_state is None else start_state
        _validate_state(self, start)
        graph = _adjacency(self)
        visited: set[StateT] = set()
        order: list[StateT] = []

        def visit(state: StateT) -> None:
            visited.add(state)
            order.append(state)
            for neighbor in graph[state]:
                if neighbor not in visited:
                    visit(neighbor)

        visit(start)
        return tuple(order)

    def bfs(self, start_state: StateT | None = None) -> tuple[StateT, ...]:
        """Traverse states breadth-first.

        Parameters
        ----------
        start_state : Hashable, optional
            Start state; defaults to the automaton's initial state.

        Returns
        -------
        tuple
            States in breadth-first visitation order.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> len(_example_dfa().bfs())
        3
        """
        start = self.initial_state if start_state is None else start_state
        _validate_state(self, start)
        graph = _adjacency(self)
        visited = {start}
        order: list[StateT] = []
        pending = deque([start])
        while pending:
            state = pending.popleft()
            order.append(state)
            for neighbor in graph[state]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    pending.append(neighbor)
        return tuple(order)

    def reachable_states_from(self, state: StateT) -> frozenset[StateT]:
        """Return states reachable from the given state, including itself.

        Parameters
        ----------
        state : Hashable
            State from which to begin the search.

        Returns
        -------
        frozenset
            The state and every state reachable from it.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> (
        ...     _example_dfa().reachable_states_from("q0")
        ...     == frozenset({"q0", "q1", "dead"})
        ... )
        True
        """
        _validate_state(self, state)
        return _reachable_from(_adjacency(self), state)

    def accessible_states(self) -> frozenset[StateT]:
        """Return states reachable from the initial state.

        Parameters
        ----------
        None

        Returns
        -------
        frozenset
            Every state accessible from the initial state, including it.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> _example_dfa().accessible_states() == frozenset({"q0", "q1", "dead"})
        True
        """
        return self.reachable_states_from(self.initial_state)

    def is_accessible(self, state: StateT) -> bool:
        """Return whether a state is reachable from the initial state.

        Parameters
        ----------
        state : Hashable
            State to test.

        Returns
        -------
        bool
            True when the state is accessible.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> _example_dfa().is_accessible("dead")
        True
        """
        _validate_state(self, state)
        return state in self.accessible_states()

    def coaccessible_states(self) -> frozenset[StateT]:
        """Return states from which at least one final state is reachable.

        Parameters
        ----------
        None

        Returns
        -------
        frozenset
            States that can reach an accepting state.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> _example_dfa().coaccessible_states() == frozenset({"q0", "q1"})
        True
        """
        graph = _adjacency(self)
        reverse_graph: dict[Hashable, list[Hashable]] = {
            state: [] for state in self.states
        }
        for source, neighbors in graph.items():
            for target in neighbors:
                reverse_graph[target].append(source)
        coaccessible = set(self.final_states)
        pending = deque(coaccessible)
        while pending:
            state = pending.popleft()
            for predecessor in reverse_graph[state]:
                if predecessor not in coaccessible:
                    coaccessible.add(predecessor)
                    pending.append(predecessor)
        return frozenset(coaccessible)

    def is_coaccessible(self, state: StateT) -> bool:
        """Return whether a state can reach a final state.

        Parameters
        ----------
        state : Hashable
            State to test.

        Returns
        -------
        bool
            True when the state is coaccessible.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> _example_dfa().is_coaccessible("dead")
        False
        """
        _validate_state(self, state)
        return state in self.coaccessible_states()

    def useful_states(self) -> frozenset[StateT]:
        """Return states that are both accessible and coaccessible.

        Parameters
        ----------
        None

        Returns
        -------
        frozenset
            States on at least one path from the initial to a final state.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> _example_dfa().useful_states() == frozenset({"q0", "q1"})
        True
        """
        return _useful_graph_states(self)

    def trim(self) -> Self:
        """Return a new automaton containing only useful states.

        Empty-language automata retain the required initial state; GNFAs also
        retain their structurally required final state.

        Parameters
        ----------
        None

        Returns
        -------
        Self
            A language-equivalent automaton with no removable states.

        Complexity
        ----------
        O(V + E) time and O(V + E) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> len(_example_dfa().trim().states)
        2
        """
        useful = set(self.useful_states())
        if hasattr(self, "final_state"):
            useful.update((self.initial_state, self.final_state))
        elif not useful:
            useful.add(self.initial_state)
        return self.induced_subautomaton(frozenset(useful))

    def is_trim(self) -> bool:
        """Return whether the automaton has no removable states.

        For an empty language, the required initial state (and the GNFA's
        required final state) do not count as removable.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if the automaton is already trimmed.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> _example_dfa().trim().is_trim()
        True
        """
        useful = self.useful_states()
        if useful:
            return self.states == useful
        required = {self.initial_state}
        if hasattr(self, "final_state"):
            required.add(self.final_state)
        return self.states == frozenset(required)

    def predecessor_states(self, state: StateT) -> frozenset[StateT]:
        """Return states with a direct transition into the given state.

        The name is distinct from ``DFA.predecessors``, which enumerates
        lexicographically preceding words.

        Parameters
        ----------
        state : Hashable
            Destination state whose immediate predecessors are requested.

        Returns
        -------
        frozenset
            States with at least one transition to ``state``.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Cormen et al., Introduction to Algorithms, section 20.2.

        Examples
        --------
        >>> _example_dfa().predecessor_states("q1") == frozenset({"q0", "q1"})
        True
        """
        _validate_state(self, state)
        graph = _adjacency(self)
        return frozenset(
            source for source, targets in graph.items() if state in targets
        )

    def induced_subautomaton(self, states: AbstractSet[StateT]) -> Self:
        """Return the subautomaton induced by the selected states.

        Parameters
        ----------
        states : Set of Hashable
            States to retain. The initial state is required; a GNFA also
            requires its final state.

        Returns
        -------
        Self
            A new automaton with transitions restricted to ``states``.

        Raises
        ------
        ValueError
            If selected states are unknown or required boundary states are absent.

        Complexity
        ----------
        O(V + E) time and O(V + E) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> (
        ...     _example_dfa()
        ...     .induced_subautomaton(frozenset({"q0", "q1"}))
        ...     .states
        ...     == frozenset({"q0", "q1"})
        ... )
        True
        """
        selected = frozenset(states)
        if not selected <= self.states:
            raise ValueError("selected states must belong to this automaton")
        if self.initial_state not in selected:
            raise ValueError("the induced subautomaton must retain the initial state")

        if hasattr(self, "final_state"):
            final_state = self.final_state
            if final_state not in selected:
                raise ValueError("a GNFA subautomaton must retain its final state")
            transitions = {
                source: {
                    target: self.transitions[source].get(target)
                    for target in selected - {self.initial_state}
                }
                for source in selected - {final_state}
            }
            transitions[final_state] = {}
            return type(self)(
                states=selected,
                input_symbols=self.input_symbols,
                transitions=transitions,
                initial_state=self.initial_state,
                final_state=final_state,
            )

        if hasattr(self, "allow_partial"):
            transitions = {
                source: {
                    symbol: target
                    for symbol, target in self.transitions[source].items()
                    if target in selected
                }
                for source in selected
            }
            return type(self)(
                states=selected,
                input_symbols=self.input_symbols,
                transitions=transitions,
                initial_state=self.initial_state,
                final_states=self.final_states & selected,
                allow_partial=True,
            )

        transitions = {
            source: {
                symbol: frozenset(target for target in targets if target in selected)
                for symbol, targets in self.transitions[source].items()
            }
            for source in selected
        }
        return type(self)(
            states=selected,
            input_symbols=self.input_symbols,
            transitions=transitions,
            initial_state=self.initial_state,
            final_states=self.final_states & selected,
        )

    def strongly_connected_components(self) -> tuple[frozenset[StateT], ...]:
        """Return strongly connected components using Tarjan's algorithm.

        Parameters
        ----------
        None

        Returns
        -------
        tuple
            Components as frozensets; their order is unspecified.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Tarjan, R. E. (1972), Depth-first search and linear graph algorithms,
        SIAM Journal on Computing 1(2), 146-160.

        Examples
        --------
        >>> frozenset({"q1"}) in _example_dfa().strongly_connected_components()
        True
        """
        return _strongly_connected_components(_adjacency(self), self.states)

    def has_cycle(self) -> bool:
        """Return whether any state belongs to a directed cycle.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if the transition graph contains a cycle.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Tarjan, R. E. (1972), Depth-first search and linear graph algorithms,
        SIAM Journal on Computing 1(2), 146-160.

        Examples
        --------
        >>> _example_dfa().has_cycle()
        True
        """
        graph = _adjacency(self)
        for component in _strongly_connected_components(graph, self.states):
            if len(component) > 1:
                return True
            state = next(iter(component))
            if state in graph[state]:
                return True
        return False

    def has_cycle_from(self, state: StateT) -> bool:
        """Return whether a cycle is reachable from the given state.

        Parameters
        ----------
        state : Hashable
            State from which the search begins.

        Returns
        -------
        bool
            True if a cycle is reachable from ``state``.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Tarjan, R. E. (1972), Depth-first search and linear graph algorithms,
        SIAM Journal on Computing 1(2), 146-160.

        Examples
        --------
        >>> _example_dfa().has_cycle_from("q0")
        True
        """
        _validate_state(self, state)
        graph = _adjacency(self)
        reachable = _reachable_from(graph, state)
        for component in _strongly_connected_components(graph, reachable):
            if len(component) > 1:
                return True
            member = next(iter(component))
            if member in graph[member]:
                return True
        return False

    def is_empty(self) -> bool:
        """Return whether no final state is reachable from the initial state.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if the accepted language is empty.

        Complexity
        ----------
        O(V + E) time and O(V) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> _example_dfa().is_empty()
        False
        """
        if hasattr(self, "isempty"):
            return self.isempty()
        return self.final_states.isdisjoint(self.accessible_states())

    def is_finite(self) -> bool:
        """Return whether the accepted language contains finitely many words.

        Epsilon-only cycles do not make an NFA language infinite. For a GNFA,
        its regular expression is converted to an NFA before checking cycles.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if the accepted language is finite.

        Complexity
        ----------
        O(V + E) time and O(V) space for DFA/NFA; conversion-dependent for GNFA.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> _example_dfa().is_finite()
        False
        """
        if hasattr(self, "final_state"):
            if self.is_empty():
                return True
            from automata.fa.nfa import NFA

            expression = self.to_regex()
            if not isinstance(expression, str):
                raise ValueError("a nonempty GNFA produced no regular expression")
            converted = NFA.from_regex(
                expression, input_symbols=self.input_symbols
            )
            return not _has_consuming_cycle(
                converted, _useful_graph_states(converted)
            )

        if hasattr(self, "isfinite"):
            return self.isfinite()
        useful = self.useful_states()
        if not useful:
            return True
        return not _has_consuming_cycle(self, useful)

    def accepts(self, input_str: str) -> bool:
        """Return whether the automaton accepts the input string.

        Parameters
        ----------
        input_str : str
            Word to test.

        Returns
        -------
        bool
            Whether the word is accepted.

        Raises
        ------
        TypeError
            If called on a GNFA, which does not read input strings.

        Complexity
        ----------
        O(n) time for DFA and O(nE) worst-case time for NFA, where n is the
        word length and E is the number of transitions.

        References
        ----------
        The automata-lib ``accepts_input`` implementation.

        Examples
        --------
        >>> _example_dfa().accepts("a")
        True
        """
        if hasattr(self, "final_state"):
            raise TypeError("GNFA does not read input strings")
        return self.accepts_input(input_str)

    def trace(self, input_str: str) -> tuple[Any, ...]:
        """Return configurations before and after each consumed symbol.

        DFA traces contain states; NFA traces contain epsilon-closed
        frozensets of active states. The initial configuration is included.

        Parameters
        ----------
        input_str : str
            Word whose execution is traced.

        Returns
        -------
        tuple
            Initial configuration followed by one configuration per symbol.

        Raises
        ------
        TypeError
            If called on a GNFA, which does not read input strings.

        Complexity
        ----------
        O(n) time for DFA and O(n(V + E)) worst-case time for NFA.

        References
        ----------
        The automata-lib ``read_input_stepwise`` execution semantics.

        Examples
        --------
        >>> _example_dfa().trace("a")
        ('q0', 'q1')
        >>> _example_nfa().trace("a")[0] == frozenset({"q0", "q1"})
        True
        """
        if hasattr(self, "final_state"):
            raise TypeError("GNFA does not read input strings")

        if hasattr(self, "allow_partial"):
            return tuple(
                self.read_input_stepwise(input_str, ignore_rejection=True)
            )

        def lambda_closure(states: Iterable[StateT]) -> frozenset[StateT]:
            closure = set(states)
            pending = list(closure)
            while pending:
                state = pending.pop()
                for target in self.transitions[state].get("", frozenset()):
                    if target not in closure:
                        closure.add(target)
                        pending.append(target)
            return frozenset(closure)

        active_states = lambda_closure((self.initial_state,))
        configurations = [active_states]
        for symbol in input_str:
            next_states = {
                target
                for state in active_states
                for target in self.transitions[state].get(symbol, frozenset())
            }
            active_states = lambda_closure(next_states)
            configurations.append(active_states)
        return tuple(configurations)
