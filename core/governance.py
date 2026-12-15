import json
import hashlib
import time
from typing import Dict, List, Any, Set, Tuple

from core.semantics import is_ownership_predicate, entity_offshore_status


def _code_hash() -> str:
    """SHA-256 от исходников ядра (S0 + резонер + семантика) — привязка к версии кода."""
    try:
        import os
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        parts = []
        for name in ("s0_continuum.py", "reasoner.py", "semantics.py", "governance.py"):
            p = os.path.join(base, name)
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    parts.append(f.read())
        return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]
    except Exception:
        return "unknown"

class GovernanceProvenanceEngine:
    """
    Advisor Governance & Provenance Engine:
    - Policy-as-Code (SHACL/Datalog institutional compliance verification).
    - Phase Invalidation (Destructive interference feedback loop: theta -> theta + pi).
    - Provenance Ledger (Cryptographic Decision-Grade Trace generation).
    """
    def __init__(self):
        self.audit_ledger: List[Dict[str, Any]] = []

    def verify_policy_compliance(self, decision_tree: Dict[str, Any], offshore_entities: Set[str], edges=None) -> Tuple[List[Dict[str, Any]], str]:
        """
        Применяет правила комплаенса (Policy-as-Code).

        ВАЖНО: если путей (inference_steps) нет, система НЕ может
        объявить результат «COMPLIANT» — она должна честно вернуть NO_PATH.
        """
        edge_list = edges if edges is not None else decision_tree.get("edges", [])
        audited_steps = []
        for step in decision_tree.get("inference_steps", []):
            path = step["path"]
            weight = step["cumulative_weight"]
            offshore_hits = sum(1 for n in path if entity_offshore_status(n, edge_list, offshore_entities))
            predicates = step.get("predicates", [])
            has_ownership = any(is_ownership_predicate(p) for p in predicates)

            # Семантическая политика: нарушение AML-409 только при наличии
            # предиката владения + вес > 25% + офшорный след.
            is_violation = (has_ownership and weight > 0.25 and offshore_hits > 0)
            rule_id = "AML-409 (Offshore Proxy Control Prohibition)" if is_violation else "KYC-PASS (Standard Compliant Link)"
            verdict = "VIOLATION" if is_violation else "OK"

            audited_step = dict(step)
            audited_step["policy_rule"] = rule_id
            audited_step["compliance_verdict"] = verdict
            audited_steps.append(audited_step)

        if not audited_steps:
            # Нет ни одного пути — связи не найдено. Никакой COMPLIANT.
            # Если резонер уже определил «недостаточно данных» — сохраняем его.
            if decision_tree.get("final_verdict") == "INSUFFICIENT_DATA":
                return [], "INSUFFICIENT_DATA"
            return [], "NO_PATH"

        has_violation = any(s["compliance_verdict"] == "VIOLATION" for s in audited_steps)
        final_verdict = "VIOLATION" if has_violation else "COMPLIANT"
        return audited_steps, final_verdict

    def create_decision_grade_package(self, query: str, decision_tree: Dict[str, Any], physical_theta, goal_gate_status: Dict[str, Any], solver_params: Dict[str, Any] = None, homeostasis: Dict[str, Any] = None, causal_trace: Dict[str, Any] = None, phases_hash: str = None) -> Dict[str, Any]:
        """Generates cryptographically verifiable Decision-Grade Provenance Package."""
        # physical_theta может быть списком фаз или dict {узел: фаза}
        if isinstance(physical_theta, dict):
            phase_values = list(physical_theta.values())
            phase_map = {str(k): round(float(v), 6) for k, v in physical_theta.items()}
        else:
            phase_values = list(physical_theta)
            phase_map = None

        solver_params = solver_params or {"dt": 0.05, "steps": 8, "K0": 1.2, "engine": "Kuramoto_RK4_Continuum"}

        package = {
            "query": query,
            "timestamp": time.time(),
            "governance_layer": "Advisor_Governance_Core",
            "physical_proof": {
                "engine": solver_params.get("engine", "Kuramoto_RK4_Continuum"),
                "solver_params": solver_params,
                "homeostasis_snapshot": homeostasis or {},
                "code_hash": _code_hash(),
                "sample_phases": [round(x, 3) for x in phase_values[:5]],
                "all_phases": phase_map,
                "causal_trace": causal_trace,
                "phases_hash_q32": phases_hash,
            },
            "symbolic_proof": decision_tree,
            "s3_goal_gate": goal_gate_status
        }

        # SHA-256 cryptographic sealing
        package_str = json.dumps(package, sort_keys=True, ensure_ascii=False)
        ledger_hash = hashlib.sha256(package_str.encode()).hexdigest()[:16]
        package["decision_grade_ledger_hash"] = ledger_hash

        self.audit_ledger.append(package)
        return package
