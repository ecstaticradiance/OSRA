"""
Двухуровневый аудит (L1 vs L3):

- L1 (резонансный отпечаток): узлы, которые «держат» резонанс
  (top_causal_nodes из Causal Tracer) + src/dst.
- L3 (дерево доказательства): узлы, реально использованные в путях вывода.

Сравнение выявляет рассогласование:
  missing_in_resonance — узлы вывода, которых нет в резонансном отпечатке
  extra_in_resonance   — узлы резонанса, не использованные в выводе
  agreement            — доля согласия (Jaccard)
"""
from typing import Dict, Any, List, Set


def _proof_nodes(decision_tree: Dict[str, Any]) -> Set[str]:
    nodes: Set[str] = set()
    for step in decision_tree.get("inference_steps", []):
        nodes.update(step.get("path", []))
    return nodes


def _resonance_nodes(causal_trace: Dict[str, Any], src: str, dst: str) -> Set[str]:
    nodes: Set[str] = {src, dst}
    top = (causal_trace or {}).get("perturbation", {}).get("top_causal_nodes", [])
    for item in top:
        node = item.get("node") if isinstance(item, dict) else None
        if node:
            nodes.add(node)
    return nodes


def _critical_nodes(causal_trace: Dict[str, Any]) -> Set[str]:
    """Узлы, помеченные как критичные (пом удалении путь исчезает)."""
    crit: Set[str] = set()
    top = (causal_trace or {}).get("perturbation", {}).get("top_causal_nodes", [])
    for item in top:
        if isinstance(item, dict) and item.get("is_critical") and item.get("node"):
            crit.add(item["node"])
    return crit


def two_level_audit(decision_tree: Dict[str, Any],
                    causal_trace: Dict[str, Any],
                    src: str, dst: str) -> Dict[str, Any]:
    proof = _proof_nodes(decision_tree)
    resonance = _resonance_nodes(causal_trace, src, dst)

    if not proof:
        return {
            "status": "no_proof",
            "proof_nodes": 0,
            "resonance_nodes": len(resonance),
            "agreement": 0.0,
        }

    missing = proof - resonance
    extra = resonance - proof
    union = proof | resonance
    agreement = round(len(proof & resonance) / len(union), 4) if union else 0.0

    # Критичные узлы (абляция) — ядро доказательства. Покрытие:
    # доля внутренних узлов пути, которые в резонансном отпечатке
    # ИЛИ помечены критичными. Конечные точки src/dst не считаем.
    internals = proof - {src, dst}
    critical = _critical_nodes(causal_trace)
    if not internals:
        coverage = 1.0
    else:
        covered_internals = internals & (resonance | critical)
        coverage = round(len(covered_internals) / len(internals), 4)

    return {
        "status": "ok",
        "proof_nodes_sorted": sorted(proof),
        "resonance_nodes_sorted": sorted(resonance),
        "critical_nodes": sorted(critical),
        "missing_in_resonance": sorted(missing),
        "extra_in_resonance": sorted(extra),
        "agreement": agreement,
        "coverage": coverage,
        "verdict": "COHERENT" if coverage >= 0.5 else "MISMATCH",
    }
