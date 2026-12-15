import math
from typing import Dict, Set, List

class S1WalsLanguageEngine:
    """
    Layer S1 & S1.5: Geometric Language & Multimodal Topology.
    Implements World Atlas of Language Structures (WALS) typology parameters 
    for zero-shot verbalization and Entanglement Morphisms for non-local synchronization.
    """
    def __init__(self, wals_config: Dict[str, str] = None):
        self.wals_config = wals_config or {
            "parameter_81a": "SVO",      # Word order: SVO, SOV, VSO, VOS, OVS, OSV
            "parameter_85a": "prepositions", # Adpositions: prepositions vs postpositions
            "parameter_30a": "full_agreement" # Agreement system
        }
        self.entanglements: Dict[str, Set[str]] = {}

    def register_entanglement_morphism(self, concept_a: str, concept_b: str):
        """Binds two concepts into a non-local phase entanglement cluster."""
        self.entanglements.setdefault(concept_a, set()).add(concept_b)
        self.entanglements.setdefault(concept_b, set()).add(concept_a)

    def trigger_entangled_shift(self, concept: str, phase_delta: float, phase_space: Dict[str, float]) -> Dict[str, float]:
        """Instantly propagates phase shifts across entangled morphological clusters."""
        if concept in self.entanglements:
            for partner in self.entanglements[concept]:
                if partner in phase_space:
                    phase_space[partner] = (phase_space[partner] + phase_delta) % (2.0 * math.pi)
        return phase_space

    def wals_linearize_triplet(self, subject: str, predicate: str, obj: str) -> str:
        """Zero-shot linearization of a semantic triplet using WALS parameter 81A word order."""
        order = self.wals_config.get("parameter_81a", "SVO").upper()
        
        if order == "SVO":
            return f"{subject} {predicate} {obj}."
        elif order == "SOV":
            return f"{subject} {obj} {predicate}."
        elif order == "VSO":
            return f"{predicate} {subject} {obj}."
        elif order == "VOS":
            return f"{predicate} {obj} {subject}."
        elif order == "OVS":
            return f"{obj} {predicate} {subject}."
        elif order == "OSV":
            return f"{obj} {subject} {predicate}."
        else:
            return f"{subject} [{predicate}] {obj}."

    def verbalize_audit_trace(self, audited_steps: List[Dict]) -> str:
        """Linearizes an entire deductive trace into natural language via WALS."""
        narrative = []
        for step in audited_steps:
            path = step.get("path", [])
            rule = step.get("applied_rule", "Rule")
            verdict = step.get("compliance_verdict", "OK")
            if len(path) >= 2:
                chain = " -> ".join(path)
                sentence = f"Investigation path [{chain}] evaluated under {rule} resulted in verdict {verdict}."
                narrative.append(sentence)
        return " ".join(narrative)
