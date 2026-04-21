"""LangGraph pipeline wiring."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    ingest_inspection,
    ingest_thermal,
    link_and_merge,
    synthesize_ddr,
)
from app.graph.state import DDRState


def _should_continue(state: DDRState) -> str:
    if state.get("error"):
        return "end"
    return "continue"


def build_graph():
    """Build the DDR synthesis graph.

    Flow:
      START → ingest_inspection → ingest_thermal → link_and_merge → synthesize_ddr → END

    We sequence the two extractors rather than parallelizing because they
    write images to the same job directory and we want clean progress streaming.
    """
    graph = StateGraph(DDRState)
    graph.add_node("ingest_inspection", ingest_inspection)
    graph.add_node("ingest_thermal", ingest_thermal)
    graph.add_node("link_and_merge", link_and_merge)
    graph.add_node("synthesize_ddr", synthesize_ddr)

    graph.add_edge(START, "ingest_inspection")
    graph.add_conditional_edges(
        "ingest_inspection",
        _should_continue,
        {"continue": "ingest_thermal", "end": END},
    )
    graph.add_conditional_edges(
        "ingest_thermal",
        _should_continue,
        {"continue": "link_and_merge", "end": END},
    )
    graph.add_conditional_edges(
        "link_and_merge",
        _should_continue,
        {"continue": "synthesize_ddr", "end": END},
    )
    graph.add_edge("synthesize_ddr", END)

    return graph.compile()


ddr_graph = build_graph()
