"""Visualization and export operations for finite automata."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable
from collections.abc import Set as AbstractSet
from math import cos, pi, sin

from graphviz import Digraph

from automata.fa.dfa import DFA
from automata.fa.gnfa import GNFA
from automata.fa.nfa import NFA


class _AutomatonDigraph(Digraph):
    """Graphviz graph plus the structured data needed by the TikZ exporter."""

    def __init__(self) -> None:
        super().__init__(name="automaton")
        self.state_nodes: tuple[tuple[str, str], ...] = ()
        self.state_ids: dict[Hashable, str] = {}
        self.initial_node = ""
        self.final_nodes: frozenset[str] = frozenset()
        self.labelled_edges: tuple[tuple[str, str, str], ...] = ()
        self.highlighted_nodes: frozenset[str] = frozenset()


def _ordered_states(automaton: DFA | NFA | GNFA) -> tuple[Hashable, ...]:
    """Return declared states in a stable display order."""
    states = automaton.states
    return tuple(
        sorted(states, key=lambda state: (type(state).__qualname__, repr(state)))
    )


def _tex_escape(value: str) -> str:
    """Escape a label for use in math-mode ``\\mathtt`` text."""
    escaped = {
        "\\": r"\backslash ",
        "{": r"\{",
        "}": r"\}",
        "_": r"\_",
        "%": r"\%",
        "&": r"\&",
        "#": r"\#",
        "$": r"\$",
        "^": r"\^{}",
        "~": r"\~{}",
        "ε": r"\varepsilon",
    }
    return "".join(escaped.get(character, character) for character in value)


def _example_visual_dfa() -> DFA:
    """Create the two-state DFA used by visualization doctests."""
    from automata_extensions import ExtendedDFA

    return ExtendedDFA(
        states=frozenset({"start", "final"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={"start": {"a": "final"}, "final": {"a": "final"}},
        initial_state="start",
        final_states=frozenset({"final"}),
        allow_partial=True,
    )


class VisualisationMixin:
    """Mixin providing stateless Graphviz and TikZ exporters."""

    def graph(
        self, *, highlighted_states: AbstractSet[Hashable] = frozenset()
    ) -> Digraph:
        """Build a Graphviz directed graph for this automaton.

        Initial states have an incoming point arrow, final states use a
        double circle, and highlighted states receive a gold fill.

        Parameters
        ----------
        highlighted_states : AbstractSet of Hashable, optional
            Existing states to emphasize, for example the current simulation
            state.

        Returns
        -------
        Digraph
            A Graphviz directed graph with labelled transitions.

        Raises
        ------
        TypeError
            If the object is not a DFA, NFA, or GNFA.
        ValueError
            If a highlighted state is not declared.

        Complexity
        ----------
        O(V log V + E log E) time and O(V + E) space.

        References
        ----------
        Graphviz DOT language documentation.

        Examples
        --------
        >>> from graphviz import Digraph
        >>> isinstance(_example_visual_dfa().graph(), Digraph)
        True
        """
        if not isinstance(self, (DFA, NFA, GNFA)):
            raise TypeError("visualization supports DFA, NFA, and GNFA objects")

        highlighted = frozenset(highlighted_states)
        if not highlighted <= self.states:
            raise ValueError("highlighted states must belong to this automaton")

        states = _ordered_states(self)
        state_ids = {state: f"q{index}" for index, state in enumerate(states)}
        final_states = (
            frozenset({self.final_state})
            if isinstance(self, GNFA)
            else frozenset(self.final_states)
        )
        graph = _AutomatonDigraph()
        graph.attr("graph", rankdir="LR", bgcolor="white")
        graph.attr("node", fontname="sans-serif", shape="circle")
        graph.attr("edge", fontname="sans-serif")
        graph.node("__initial", label="", shape="point", width="0.15")
        graph.state_nodes = tuple(
            (state_ids[state], str(state)) for state in states
        )
        graph.state_ids = state_ids
        graph.initial_node = state_ids[self.initial_state]
        graph.final_nodes = frozenset(
            state_ids[state] for state in final_states
        )
        graph.highlighted_nodes = frozenset(
            state_ids[state] for state in highlighted
        )

        for state in states:
            node_id = state_ids[state]
            is_highlighted = state in highlighted
            graph.node(
                node_id,
                label=str(state),
                shape="doublecircle" if state in final_states else "circle",
                style="filled" if is_highlighted else "solid",
                fillcolor="gold" if is_highlighted else "white",
            )
        graph.edge("__initial", graph.initial_node)

        labels_by_edge: dict[tuple[Hashable, Hashable], set[str]] = defaultdict(set)
        if isinstance(self, DFA):
            for source, paths in self.transitions.items():
                for symbol, target in paths.items():
                    labels_by_edge[source, target].add(symbol or "ε")
        elif isinstance(self, NFA):
            for source, paths in self.transitions.items():
                for symbol, targets in paths.items():
                    for target in targets:
                        labels_by_edge[source, target].add(symbol or "ε")
        else:
            for source, paths in self.transitions.items():
                for target, expression in paths.items():
                    if expression is not None:
                        labels_by_edge[source, target].add(expression or "ε")

        edge_data = tuple(
            (
                state_ids[source],
                state_ids[target],
                ", ".join(sorted(labels)),
            )
            for (source, target), labels in sorted(
                labels_by_edge.items(),
                key=lambda edge: (
                    state_ids[edge[0][0]],
                    state_ids[edge[0][1]],
                ),
            )
        )
        graph.labelled_edges = edge_data
        for source_id, target_id, label in edge_data:
            graph.edge(source_id, target_id, label=label)
        return graph

    def dot(
        self, *, highlighted_states: AbstractSet[Hashable] = frozenset()
    ) -> str:
        """Return the DOT source generated by :meth:`graph`.

        Parameters
        ----------
        highlighted_states : AbstractSet of Hashable, optional
            Existing states to emphasize.

        Returns
        -------
        str
            Graphviz DOT source.

        Complexity
        ----------
        O(V log V + E log E) time and O(V + E) space.

        References
        ----------
        Graphviz DOT language documentation.

        Examples
        --------
        >>> _example_visual_dfa().dot().startswith("digraph")
        True
        """
        return self.graph(highlighted_states=highlighted_states).source

    def svg(
        self, *, highlighted_states: AbstractSet[Hashable] = frozenset()
    ) -> str:
        """Render the graph as an SVG document.

        Parameters
        ----------
        highlighted_states : AbstractSet of Hashable, optional
            Existing states to emphasize.

        Returns
        -------
        str
            UTF-8 SVG document.

        Complexity
        ----------
        Graphviz-dependent; O(V + E) output space.

        References
        ----------
        Graphviz DOT language documentation.

        Examples
        --------
        >>> _example_visual_dfa().svg().lstrip().startswith("<?xml")
        True
        """
        return self.graph(highlighted_states=highlighted_states).pipe(
            format="svg"
        ).decode("utf-8")

    def png(
        self, *, highlighted_states: AbstractSet[Hashable] = frozenset()
    ) -> bytes:
        """Render the graph as a PNG image.

        Parameters
        ----------
        highlighted_states : AbstractSet of Hashable, optional
            Existing states to emphasize.

        Returns
        -------
        bytes
            PNG image data.

        Complexity
        ----------
        Graphviz-dependent; O(V + E) output space.

        References
        ----------
        Graphviz DOT language documentation.

        Examples
        --------
        >>> _example_visual_dfa().png().startswith(b"\\x89PNG")
        True
        """
        return self.graph(highlighted_states=highlighted_states).pipe(
            format="png"
        )

    def pdf(
        self, *, highlighted_states: AbstractSet[Hashable] = frozenset()
    ) -> bytes:
        """Render the graph as a PDF document.

        Parameters
        ----------
        highlighted_states : AbstractSet of Hashable, optional
            Existing states to emphasize.

        Returns
        -------
        bytes
            PDF document data.

        Complexity
        ----------
        Graphviz-dependent; O(V + E) output space.

        References
        ----------
        Graphviz DOT language documentation.

        Examples
        --------
        >>> _example_visual_dfa().pdf().startswith(b"%PDF")
        True
        """
        return self.graph(highlighted_states=highlighted_states).pipe(
            format="pdf"
        )

    def tikz(
        self, *, highlighted_states: AbstractSet[Hashable] = frozenset()
    ) -> str:
        """Export the graph as a standalone TikZ picture.

        Nodes, labels, and edges are read from the same Graphviz graph built by
        :meth:`graph`; this exporter does not reconstruct automaton transitions.

        Parameters
        ----------
        highlighted_states : AbstractSet of Hashable, optional
            Existing states to emphasize.

        Returns
        -------
        str
            TikZ source for a ``tikzpicture`` environment.

        Complexity
        ----------
        O(V + E) time and output space.

        References
        ----------
        Till Tantau, The TikZ and PGF Packages.

        Examples
        --------
        >>> _example_visual_dfa().tikz().startswith(r"\\begin{tikzpicture}")
        True
        """
        graph = self.graph(highlighted_states=highlighted_states)
        if not isinstance(graph, _AutomatonDigraph):
            raise TypeError("graph() did not return the expected automaton graph")

        count = len(graph.state_nodes)
        radius = max(2.0, count * 0.6)
        positions: dict[str, tuple[float, float]] = {}
        lines = [
            r"\begin{tikzpicture}[>=stealth,auto]",
            r"\tikzset{state/.style={circle,draw,minimum size=8mm}}",
        ]
        for index, (node_id, label) in enumerate(graph.state_nodes):
            angle = 2 * pi * index / max(count, 1)
            x = radius * cos(angle)
            y = radius * sin(angle)
            positions[node_id] = (x, y)
            styles = ["state"]
            if node_id in graph.final_nodes:
                styles.append("double")
            if node_id in graph.highlighted_nodes:
                styles.append("fill=yellow!40")
            lines.append(
                f"\\node[{','.join(styles)}] ({node_id}) at "
                f"({x:.2f},{y:.2f}) {{$\\mathtt{{{_tex_escape(label)}}}$}};"
            )

        initial_x, initial_y = positions[graph.initial_node]
        lines.append(
            f"\\draw[->] ({initial_x - 1:.2f},{initial_y:.2f}) -- "
            f"({graph.initial_node});"
        )
        for source, target, label in graph.labelled_edges:
            escaped_label = _tex_escape(label)
            if source == target:
                edge_style = "out=45,in=135,looseness=8"
            else:
                edge_style = "bend left=12"
            lines.append(
                f"\\path[->] ({source}) edge[{edge_style}] "
                f"node[above] {{$\\mathtt{{{escaped_label}}}$}} ({target});"
            )
        lines.append(r"\end{tikzpicture}")
        return "\n".join(lines)
