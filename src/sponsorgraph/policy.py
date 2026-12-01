"""Route-scoped eligibility is independent of ranking utility."""

from .decision import prepare_decision
from .evidence import canonical_url, digest, materialize
from .graph import build_graph, explain_connection

MODES = ("cash", "in_kind")


def eligibility(evidence, campaign, organization, mode, *, rows=None):
    if mode not in MODES:
        raise ValueError("invalid support mode")
    if rows is None:
        rows = evidence.claims.values()
    scoped = [row for row in rows if row.mode == mode and row.campaign == campaign
              and evidence.canonical(row.organization) == organization]
    requirements = [row for row in scoped if row.kind == "requirement"
                    and row.directness == "direct" and row.polarity == "support"
                    and evidence.status(row) == "accepted"]
    applicant_scope = digest(evidence.ledger.applicant_scope)
    routes = {}
    for key in sorted({row.key for row in requirements}):
        route_requirements = [evidence.describe(row) for row in requirements if row.key == key]
        decisions = [
            evidence.describe(row) for row in scoped if row.kind == "eligibility"
            and row.key == key and row.applicant_scope_sha256 == applicant_scope
            and row.directness == "direct" and evidence.status(row) == "accepted"
        ]
        polarities = {row["polarity"] for row in decisions}
        state = "unknown"
        if polarities == {"negative"}:
            state = "ineligible"
        elif (polarities == {"support"} and any(not row["stale"] for row in decisions)
              and all(not row["stale"] for row in route_requirements)):
            state = "eligible"
        routes[key] = {
            "state": state,
            "determinations": decisions,
            "requirements": route_requirements,
        }
    route_states = {route["state"] for route in routes.values()}
    state = "unknown"
    if "eligible" in route_states:
        state = "eligible"
    elif route_states == {"ineligible"}:
        state = "ineligible"
    support = [evidence.describe(row) for row in scoped
               if row.kind == "support" and evidence.status(row) == "accepted"]
    return {
        "state": state,
        "action": {"eligible": "eligible_for_shortlist", "ineligible": "blocked", "unknown": "verify_eligibility"}[state],
        "routes": routes,
        "support_status": "documented_precedent" if support else "unknown",
        "support_evidence": support,
    }


def pilot_report(snapshot, campaign_id, *, mode="cash"):
    if mode not in MODES:
        raise ValueError("invalid support mode")
    dataset, evidence = materialize(snapshot)
    decision = prepare_decision(dataset, campaign_id)
    graph = build_graph(dataset)
    campaign_nodes = {row.id for row in dataset.campaigns}
    prior_events = {row.edge_target for row in evidence.claims.values() if row.campaign == campaign_id
                    and row.key == "prior-campaign" and row.kind == "relationship"
                    and row.polarity == "support" and row.edge_target in campaign_nodes
                    and evidence.status(row) == "accepted"}
    organizations = {row.id: row.name for row in dataset.organizations}
    segments = {evidence.canonical(org): group for org, group in snapshot.ledger.prospect_segments.items()}
    accepted = {org: [] for org in decision.ids}
    all_claims = {org: [] for org in decision.ids}
    for row in evidence.claims.values():
        org = evidence.canonical(row.organization)
        if org in all_claims:
            all_claims[org].append(row)
            if evidence.status(row) == "accepted":
                accepted[org].append(row)
    prospects = decision.explain()
    for prospect in prospects:
        org = prospect["organization"]
        rows = [row for row in all_claims[org] if row.campaign == campaign_id]
        prospect["name"] = organizations[org]
        prospect["segment"] = segments.get(org)
        prospect["support_modes"] = {key: eligibility(evidence, campaign_id, org, key, rows=rows) for key in MODES}
        prospect["prior_innovateatl_relationship"] = [
            evidence.describe(row) for row in accepted[org] if row.kind == "relationship"
            and row.key == "prior-campaign" and row.campaign == campaign_id and row.polarity == "support"
            and row.edge_target in prior_events
        ]
        prospect["cohort"] = ("documented_prior_participant_or_partner" if prospect["prior_innovateatl_relationship"]
                              else "newly_identified_in_this_snapshot")
        prospect["supplemental_evidence"] = [
            evidence.describe(row) for row in rows if row.kind in {"program", "route"}
        ]
        prospect["connections"] = explain_connection(graph, org, campaign_id)
        prospect["prior_event_paths"] = {
            event: explain_connection(graph, org, event) for event in sorted(prior_events)
        }
        prospect["documented_citations"] = len({canonical_url(evidence.sources[row.source_id].url)
                                                for row in accepted[org]})
    return {
        "campaign": campaign_id,
        "applicant_scope": snapshot.ledger.applicant_scope,
        "applicant_scope_sha256": digest(snapshot.ledger.applicant_scope),
        "score_scope": "Original campaign fit utility, shared across support modes. The route gate is mode-specific.",
        "dataset_kind": dataset.kind,
        "mode": mode,
        "policy": decision.policy,
        "prospects": prospects,
        "actionable_shortlist": [row["organization"] for row in prospects
                                 if row["support_modes"][mode]["state"] == "eligible"],
        "quality": evidence.quality(),
    }
