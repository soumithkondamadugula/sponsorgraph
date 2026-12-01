"""Evidence-backed relationship queries over a directed property graph."""

import networkx as nx

# Each step declares the edge's stored direction relative to the traversal.
DIRECT = (
    ("sponsored", True), ("participated_in", True), ("partnered_with", True),
    ("hosted_by", False),
)
PATHS = {
    "documented_link": tuple((step,) for step in DIRECT),
    "shared_theme": ((("interested_in", True), ("targets", False)),),
    "industry_relevance": ((("operates_in", True), ("industry_relevant_to", True), ("targets", False)),),
    "partner_connection": tuple(
        (("partnered_with", forward), step) for forward in (True, False) for step in DIRECT
    ),
}


def build_graph(dataset):
    graph = nx.MultiDiGraph()
    for nodes, default_kind in ((dataset.organizations, "organization"), (dataset.campaigns, "campaign"),
                                (dataset.topics, None)):
        for node in nodes:
            graph.add_node(node.id, name=node.name, kind=default_kind or node.kind)

    evidence = {item.id: item.model_dump(mode="json") for item in dataset.evidence}
    for row in dataset.relationships:
        graph.add_edge(row.source, row.target, key=row.id, relation=row.relation,
                       evidence=[evidence[key] for key in row.evidence_ids])
    return graph


def _paths(graph, node, target, pattern, visited):
    if not pattern:
        if node == target:
            yield []
        return

    relation, forward = pattern[0]
    edges = graph.out_edges if forward else graph.in_edges
    for source, destination, key, attrs in sorted(edges(node, keys=True, data=True)):
        neighbor = destination if forward else source
        if attrs["relation"] != relation or neighbor in visited:
            continue
        step = {"id": key, "source": source, "target": destination, "forward": forward, **attrs}
        for tail in _paths(graph, neighbor, target, pattern[1:], visited | {neighbor}):
            yield [step, *tail]


def explain_connection(graph, organization, campaign):
    """Return documented paths with traversal direction and source metadata."""
    for node, kind in ((organization, "organization"), (campaign, "campaign")):
        if node not in graph or graph.nodes[node]["kind"] != kind:
            raise ValueError(f"unknown {kind}: {node}")
    results = []
    for meaning, patterns in PATHS.items():
        for pattern in patterns:
            for steps in _paths(graph, organization, campaign, pattern, {organization}):
                results.append({"type": meaning, "steps": steps})
    return results
