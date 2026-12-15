"""
Компактное хранение снимков графа: диффы вместо полных копий.

Снимок графа = {"nodes": [...], "edges": [[s,o,w,p], ...], "offshore_entities": [...]}

Форматы хранения в ledger:
  {"format": "full", ...} — полный снимок
  {"format": "diff", "base_index": N, "diff": {...}} — изменения относительно базовой записи N
"""

from typing import Dict, Any, List


def _edge_key(e) -> tuple:
    return (str(e[0]), str(e[1]), float(e[2]), str(e[3]))


def snapshot_diff(prev: Dict[str, Any], cur: Dict[str, Any]) -> Dict[str, Any]:
    """Возвращает изменения от prev к cur."""
    prev_nodes = set(prev.get("nodes", []))
    cur_nodes = set(cur.get("nodes", []))
    prev_edges = {_edge_key(e) for e in prev.get("edges", [])}
    cur_edges = {_edge_key(e) for e in cur.get("edges", [])}
    prev_off = set(prev.get("offshore_entities", []))
    cur_off = set(cur.get("offshore_entities", []))

    return {
        "added_nodes": sorted(cur_nodes - prev_nodes),
        "removed_nodes": sorted(prev_nodes - cur_nodes),
        "added_edges": [list(e) for e in sorted(cur_edges - prev_edges)],
        "removed_edges": [list(e) for e in sorted(prev_edges - cur_edges)],
        "added_offshore": sorted(cur_off - prev_off),
        "removed_offshore": sorted(prev_off - cur_off),
    }


def snapshot_apply(base: Dict[str, Any], diff: Dict[str, Any]) -> Dict[str, Any]:
    """Применяет diff к базовому снимку."""
    nodes = list(base.get("nodes", []))
    edges = [list(e) for e in base.get("edges", [])]
    offshore = list(base.get("offshore_entities", []))

    for n in diff.get("removed_nodes", []):
        if n in nodes:
            nodes.remove(n)
    for n in diff.get("added_nodes", []):
        if n not in nodes:
            nodes.append(n)

    edge_set = {_edge_key(e) for e in edges}
    for e in diff.get("removed_edges", []):
        edge_set.discard(_edge_key(e))
    for e in diff.get("added_edges", []):
        edge_set.add(_edge_key(e))
    edges = [list(e) for e in sorted(edge_set)]

    for n in diff.get("removed_offshore", []):
        if n in offshore:
            offshore.remove(n)
    for n in diff.get("added_offshore", []):
        if n not in offshore:
            offshore.append(n)

    return {"nodes": nodes, "edges": edges, "offshore_entities": offshore}


def restore_from_ledger(entries: List[Dict], index: int) -> Dict[str, Any]:
    """
    Восстанавливает полный снимок графа для записи index по цепочке диффов.
    entries — список записей ledger (payload.graph_snapshot).
    """
    if index < 0:
        index = len(entries) + index
    if index < 0 or index >= len(entries):
        return {"nodes": [], "edges": [], "offshore_entities": []}
    snap = entries[index].get("payload", {}).get("graph_snapshot") or {}
    if snap.get("format") == "full":
        return snap
    base_index = snap.get("base_index")
    if base_index is None or base_index < 0:
        return snap
    base = restore_from_ledger(entries, base_index)
    return snapshot_apply(base, snap.get("diff", {}))
