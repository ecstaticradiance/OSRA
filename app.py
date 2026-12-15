import os
import json
import hashlib
import streamlit as st
import pandas as pd
from core.parser import LLMParser
from core.reasoner import SemanticReasoner

st.set_page_config(
    page_title="Advisor OSRA Dashboard",
    page_icon="🛡️",
    layout="wide"
)

# Custom CSS styling
st.markdown("""
<style>
    .main-header { font-size: 2.2rem; font-weight: 700; color: #1E3A8A; }
    .sub-header { font-size: 1.2rem; color: #4B5563; }
    .violation-badge { background-color: #FEE2E2; color: #991B1B; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
    .ok-badge { background-color: #DCFCE7; color: #166534; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="main-header">🛡️ Advisor OSRA: Decision-Grade AI Dashboard</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Hybrid Oscillatory-Semantic Reasoning Architecture (Kuramoto Physics + Deterministic Semantic Tree + LLM Parser)</p>', unsafe_allow_html=True)
st.markdown("---")

# Initialize Session State KG (Format: Subject, Object, Weight, Predicate)
if "nodes" not in st.session_state:
    st.session_state.nodes = ["A", "B", "C", "D", "Ya", "SheltonStreet", "FirstSentience", "1stFormations"]
if "edges" not in st.session_state:
    st.session_state.edges = [
        ("A", "B", 0.9, "owns"),
        ("B", "C", 0.8, "owns"),
        ("C", "Ya", 0.6, "owns"),
        ("A", "D", 0.2, "owns"),
        ("D", "Ya", 0.3, "owns"),
        ("1stFormations", "FirstSentience", 0.95, "certifiesAddressFor"),
        ("FirstSentience", "SheltonStreet", 0.99, "hasRegisteredOffice")
    ]
if "offshore" not in st.session_state:
    st.session_state.offshore = {"B", "C", "1stFormations"}

# Sidebar Controls
st.sidebar.header("⚙️ Investigation Parameters")
src_node = st.sidebar.selectbox("Source Entity", st.session_state.nodes, index=0)
dst_node = st.sidebar.selectbox("Target Entity", st.session_state.nodes, index=4)

st.sidebar.markdown("---")
st.sidebar.subheader("📄 Document Ingestion (LLM API (Mercury))")
doc_input = st.sidebar.text_area("Corporate/Legal Document Text", value="1st Formations Limited certifies service address for officer of FirstSentience Ltd at 71-75 Shelton Street.")

if st.sidebar.button("Ingest via LLM & Run Analysis"):
    parser = LLMParser()
    with st.spinner("Parsing document via LLM API (Mercury)..."):
        triplets = parser.parse_document_to_triplets(doc_input)
        for item in triplets:
            # LLM returns [s, p, o, w] -> convert to (s, o, float(w), p)
            s, p, o, w = item[0], item[1], item[2], float(item[3])
            edge_tuple = (s, o, w, p)
            if edge_tuple not in st.session_state.edges:
                st.session_state.edges.append(edge_tuple)
            if s not in st.session_state.nodes: st.session_state.nodes.append(s)
            if o not in st.session_state.nodes: st.session_state.nodes.append(o)
    st.sidebar.success(f"Successfully ingested {len(triplets)} triplets!")

# Main Layout
col1, col2 = st.columns([1.2, 1.8])

with col1:
    st.subheader("🌐 Knowledge Graph State")
    edge_data = [{"Subject": str(e[0]), "Predicate": str(e[3]), "Object": str(e[1]), "Weight": float(e[2])} for e in st.session_state.edges]
    df_edges = pd.DataFrame(edge_data)
    st.dataframe(df_edges, width='stretch')

    st.subheader("⚙️ System Parameters")
    st.write(f"**Total Nodes:** {len(st.session_state.nodes)}")
    st.write(f"**Total Edges:** {len(st.session_state.edges)}")
    st.write(f"**Offshore Entities:** {list(st.session_state.offshore)}")

with col2:
    st.subheader("🌳 Semantic Reasoning Decision Tree (Auditable Trace)")
    
    reasoner = SemanticReasoner(st.session_state.nodes, st.session_state.edges, st.session_state.offshore)
    decision_tree, theta = reasoner.build_decision_tree(src_node, dst_node)

    verdict = decision_tree["final_verdict"]
    if verdict == "VIOLATION":
        st.markdown(f'### Final Verdict: <span class="violation-badge">{verdict}</span>', unsafe_allow_html=True)
    elif verdict == "OK":
        st.markdown(f'### Final Verdict: <span class="ok-badge">{verdict}</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'### Final Verdict: <b>{verdict}</b>', unsafe_allow_html=True)

    st.write(f"**Total Candidate Paths Explored:** {decision_tree['total_paths']}")

    st.markdown("---")
    st.markdown("#### Deductive Inference Steps")
    
    for idx, step in enumerate(decision_tree["inference_steps"]):
        path_str = " -> ".join(step["path"])
        v_class = "violation-badge" if step["verdict"] == "VIOLATION" else "ok-badge"
        
        with st.expander(f"Path {idx+1}: {path_str} | Rule: {step['applied_rule']} [{step['verdict']}]"):
            st.markdown(f"**Cumulative Weight:** `{step['cumulative_weight']}`")
            st.markdown(f"**Kuramoto Phase Order Parameter ($R$):** `{step['phase_order_param']}`")
            st.markdown(f"**Applied Rule:** `{step['applied_rule']}`")
            st.markdown(f"**Verdict:** <span class='{v_class}'>{step['verdict']}</span>", unsafe_allow_html=True)
            
            st.markdown("**Deductive Premises:**")
            for p in step["premises"]:
                st.code(p, language="text")

    st.markdown("---")
    st.subheader("🔒 Decision-Grade Provenance Ledger")
    package = {
        "query": f"{src_node} -> {dst_node}",
        "decision_tree": decision_tree,
        "physical_states_sample": [round(x, 3) for x in theta[:5]]
    }
    trace_hash = hashlib.sha256(json.dumps(package, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    st.text(f"Immutable Trace Hash: {trace_hash}")
    
    if st.button("Save Audit Trace to trace.json"):
        with open("trace.json", "w", encoding="utf-8") as f:
            json.dump(package, f, ensure_ascii=False, indent=2)
        st.success("Successfully exported trace.json!")
