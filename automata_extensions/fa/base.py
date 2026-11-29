"""Shared base class for extended finite automata."""

from automata.fa.fa import FA

from .mixins import (
    AnalyseMixin,
    ConversionMixin,
    GrammaireMixin,
    VisualisationMixin,
)


class ExtendedFA(
    AnalyseMixin,
    ConversionMixin,
    GrammaireMixin,
    VisualisationMixin,
    FA,
):
    """Common base for automata-lib finite automata extensions."""
