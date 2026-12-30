"""Relationship graph construction from entities and records."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

import networkx as nx

from ..models import EvidenceRecord, Entity, EntityRecordLink


def build_graph(db, case_id: int, date_from=None, date_to=None, entity_filter=None) -> dict:
    records = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id).all()
    if date_from:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
            records = [r for r in records if r.timestamp_utc and r.timestamp_utc >= dt]
        except Exception:
            pass
    if date_to:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
            records = [r for r in records if r.timestamp_utc and r.timestamp_utc <= dt]
        except Exception:
            pass

    G = nx.Graph()
    node_meta: dict[str, dict] = {}
    edge_weights: Counter = Counter()

    def add_node(nid, label, ntype, val=1):
        if nid not in node_meta:
            node_meta[nid] = {"id": nid, "label": label, "type": ntype, "val": val}
        else:
            node_meta[nid]["val"] += val

    # Contacts as nodes
    contacts = set()
    for r in records:
        for c in (r.sender, r.recipient):
            if c:
                contacts.add(c)
    for c in contacts:
        add_node(f"contact:{c}", c, "contact", 1)

    # Entities
    entities = db.query(Entity).filter(Entity.case_id == case_id).all()
    for e in entities:
        if entity_filter and entity_filter.lower() not in e.normalized_value:
            continue
        add_node(f"entity:{e.id}", e.value, e.entity_type, e.frequency or 1)

    # Edges: communication between sender and recipient
    for r in records:
        if r.sender and r.recipient and r.sender != r.recipient:
            key = tuple(sorted([f"contact:{r.sender}", f"contact:{r.recipient}"]))
            edge_weights[key] += 1

    # Edges: co-occurrence of entities within same record
    rec_entities: dict[int, list[int]] = defaultdict(list)
    for link in db.query(EntityRecordLink).join(Entity).filter(Entity.case_id == case_id).all():
        rec_entities[link.record_id].append(link.entity_id)
    for rid, eids in rec_entities.items():
        for i in range(len(eids)):
            for j in range(i + 1, len(eids)):
                a = f"entity:{eids[i]}"
                b = f"entity:{eids[j]}"
                key = tuple(sorted([a, b]))
                edge_weights[key] += 1

    # Edges: contact <-> entity if entity appears in record with that contact
    for r in records:
        ents_in_rec = []
        try:
            ents = json.loads(r.entities_json or "[]")
        except Exception:
            ents = []
        # map entity values to ids
        for e in entities:
            if any(e.value == x.get("value") for x in ents):
                if r.sender:
                    edge_weights[tuple(sorted([f"contact:{r.sender}", f"entity:{e.id}"]))] += 1
                if r.recipient:
                    edge_weights[tuple(sorted([f"contact:{r.recipient}", f"entity:{e.id}"]))] += 1

    # Build output
    nodes = [{"id": n["id"], "name": n["label"], "type": n["type"], "val": n["val"]} for n in node_meta.values()]
    links = [{"source": k[0], "target": k[1], "value": v} for k, v in edge_weights.items() if k[0] in node_meta and k[1] in node_meta]

    # Centrality
    G2 = nx.Graph()
    for n in nodes:
        G2.add_node(n["id"])
    for l in links:
        G2.add_edge(l["source"], l["target"], weight=l["value"])
    centrality = nx.degree_centrality(G2) if G2.number_of_nodes() else {}
    communities = {}
    try:
        from networkx.algorithms.community import greedy_modularity_communities
        comms = list(greedy_modularity_communities(G2))
        for i, c in enumerate(comms):
            for node in c:
                communities[node] = i
    except Exception:
        pass

    for n in nodes:
        n["centrality"] = round(centrality.get(n["id"], 0.0), 4)
        n["community"] = communities.get(n["id"], 0)

    return {
        "nodes": nodes,
        "links": links,
        "stats": {
            "node_count": len(nodes),
            "edge_count": len(links),
            "density": round(nx.density(G2), 4) if G2.number_of_nodes() > 1 else 0.0,
        },
    }
