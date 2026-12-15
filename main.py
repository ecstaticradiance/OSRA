import os
import json
import hashlib
import time
from core.parser import LLMParser
from core.reasoner import SemanticReasoner

def main():
    print("==================================================")
    print(" ADVISOR OSRA: Hybrid Wave-Semantic Reasoning Core")
    print("==================================================")

    # 1. Base Knowledge Graph setup
    nodes = ["A", "B", "C", "D", "Ya", "SheltonStreet", "FirstSentience", "1stFormations"]
    edges = [
        ("A", "B", 0.9, "owns"),
        ("B", "C", 0.8, "owns"),
        ("C", "Ya", 0.6, "owns"),
        ("A", "D", 0.2, "owns"),
        ("D", "Ya", 0.3, "owns")
    ]
    offshore = {"B", "C", "1stFormations"}

    reasoner = SemanticReasoner(nodes, edges, offshore)
    parser = LLMParser()

    # 2. Ingest document via LLM parser
    sample_doc = """
    1st Formations Limited certifies service address for officer of FirstSentience Ltd. 
    It is noted that this company and its officers now have full authority to use our address (71-75 Shelton Street, Covent Garden, London).
    """
    print("\n[Step 1] Ingesting document via LLM API (Mercury)...")
    triplets = parser.parse_document_to_triplets(sample_doc)
    for s, p, o, w in triplets:
        reasoner.add_edge(s, o, w, p)
    print(f"Ingested Triplets into KG: {triplets}")

    # 3. Execute Semantic Reasoning Investigation
    src, dst = "A", "Ya"
    print(f"\n[Step 2] Executing Semantic Reasoning Decision Tree for [{src} -> {dst}]...")
    decision_tree, theta = reasoner.build_decision_tree(src, dst)

    # 4. Generate Provenance Audit Package
    package = {
        "timestamp": time.time(),
        "query": f"{src} -> {dst}",
        "decision_tree": decision_tree,
        "physical_states_sample": [round(x, 3) for x in theta[:5]]
    }
    
    trace_hash = hashlib.sha256(json.dumps(package, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    package["decision_grade_hash"] = trace_hash

    # 5. Output results
    print(f"\n[Result] Final Verdict: {decision_tree['final_verdict']}")
    print(f"[Result] Decision-Grade Trace Hash: {trace_hash}")
    for idx, step in enumerate(decision_tree["inference_steps"]):
        print(f"  Step {idx+1}: {' -> '.join(step['path'])} | Rule: {step['applied_rule']} | Verdict: {step['verdict']}")

    output_path = os.path.abspath("trace.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(package, f, ensure_ascii=False, indent=2)
    print(f"\n[Success] Audit trace successfully persisted to {output_path}")

if __name__ == "__main__":
    main()
