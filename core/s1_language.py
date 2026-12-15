import math

class S1GeometricLanguagePipeline:
    """
    Layer S1 & S1.5: Geometric Language & Multimodal Topology.
    Implements WALS-driven zero-shot linearization (SVO/SOV/VSO alignment) 
    and Entanglement Morphisms for non-local concept synchronization.
    """
    def __init__(self, wals_profile=None):
        # Default WALS parameters (e.g., Parameter 81A: Order of Subject, Object and Verb)
        # 'SVO' = Subject-Verb-Object, 'SOV' = Subject-Object-Verb, 'VSO' = Verb-Subject-Object
        self.wals_profile = wals_profile or {
            "order_81a": "SVO",
            "adpositions_85a": "prepositions",
            "agreement_30a": "full_agreement"
        }
        self.entanglements = {} # concept_a -> set of entangled concepts

    def register_entanglement(self, concept_a, concept_b):
        """Establishes a non-local phase entanglement morphism between two concepts."""
        self.entanglements.setdefault(concept_a, set()).add(concept_b)
        self.entanglements.setdefault(concept_b, set()).add(concept_a)

    def propagate_entanglement(self, concept, phase_delta, phase_dict):
        """Instantly shifts phases of entangled concepts without graph traversal."""
        if concept in self.entanglements:
            for entangled in self.entanglements[concept]:
                if entangled in phase_dict:
                    phase_dict[entangled] = (phase_dict[entangled] + phase_delta) % (2 * math.pi)
        return phase_dict

    def wals_linearize_predicate(self, subject, predicate, obj):
        """
        Zero-shot linearization of a semantic triplet (Subject, Predicate, Object)
        based on WALS typological parameters (81A word order).
        """
        order = self.wals_profile.get("order_81a", "SVO")
        
        if order == "SVO":
            return f"{subject} {predicate} {obj}."
        elif order == "SOV":
            return f"{subject} {obj} {predicate}."
        elif order == "VSO":
            return f"{predicate} {subject} {obj}."
        elif order == "OSV":
            return f"{obj} {subject} {predicate}."
        else:
            return f"{subject} [{predicate}] {obj}."

    def verbalize_proof_graph(self, proofs):
        """Linearizes an entire deductive proof tree into natural language via WALS."""
        sentences = []
        for step in proofs:
            path = step.get("path", [])
            rule = step.get("applied_rule", "Rule")
            verdict = step.get("verdict", "OK")
            
            if len(path) >= 2:
                # Construct chain description
                chain_text = f" -> ".join(path)
                sentence = f"Path [{chain_text}] evaluated under {rule} yields verdict {verdict}."
                sentences.append(sentence)
        return " ".join(sentences)
