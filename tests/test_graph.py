import pytest

from sponsorgraph.graph import build_graph, explain_connection


def test_typed_paths_carry_complete_provenance(dataset):
    graph = build_graph(dataset)
    north = explain_connection(graph, "north", "demo")
    assert [path["type"] for path in north] == ["documented_link", "shared_theme"]
    assert [step["forward"] for step in north[1]["steps"]] == [True, False]
    assert north[1]["steps"][1]["source"] == "demo"
    assert north[1]["steps"][1]["relation"] == "targets"
    assert north[1]["steps"][1]["evidence"][0]["source_url"] == "https://event.example.org/about"

    skyline = explain_connection(graph, "skyline", "demo")
    assert [path["type"] for path in skyline] == ["industry_relevance"]
    assert len(skyline[0]["steps"]) == 3

    forge = explain_connection(graph, "forge", "demo")
    assert [path["type"] for path in forge] == ["partner_connection"]
    assert [step["forward"] for step in forge[0]["steps"]] == [False, True]
    assert not graph.has_edge("forge", "demo")


def test_disconnected_or_missing_nodes(dataset):
    graph = build_graph(dataset)
    assert explain_connection(graph, "unmapped", "demo") == []
    with pytest.raises(ValueError, match="unknown organization"):
        explain_connection(graph, "education-services", "demo")
    with pytest.raises(ValueError, match="unknown campaign"):
        explain_connection(graph, "north", "nowhere")
