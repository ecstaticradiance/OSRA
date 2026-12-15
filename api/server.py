import os
import json
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

from core.s0_continuum import KuramotoContinuumEngine
from core.s1_wals import S1WalsLanguageEngine
from core.s2_cognition import S2TripartiteCognitiveControl
from core.s3_hyperphasor import S3GoalHyperphasor
from core.governance import GovernanceProvenanceEngine
from core.parser import LLMParser
from core.reasoner import SemanticReasoner
from core.agent import AdvisorChatAgent
from core.graph_store import GraphStore
from core.ingest_worker import IngestWorker
from core.engines import SemanticProbe
from core.hypotheses import HypothesisGenerator
from core.ontology import OntologyEngine
from core.llm import LLMClient
from core.filters import clean_triplets, clean_graph
from core.export_pdf import ledger_to_pdf
from core.snapshot_diff import snapshot_diff, snapshot_apply

FULL_SNAPSHOT_THRESHOLD = 2000  # суммарное число узлов+рёбер, при котором храним full


def _snapshot_from_graph(graph) -> Dict[str, Any]:
    return {
        "nodes": list(graph.get("nodes", [])),
        "edges": [list(e) for e in graph.get("edges", [])],
        "offshore_entities": list(graph.get("offshore_entities", [])),
    }


def _restore_snapshot(entries: List[Dict[str, Any]], index: int) -> Dict[str, Any]:
    """Восстанавливает полный снимок графа для записи index (по цепочке диффов)."""
    entry = entries[index]
    snap = entry.get("payload", {}).get("graph_snapshot") or {}
    if snap.get("format") == "full":
        return snap
    base_index = snap.get("base_index")
    if base_index is None or base_index < 0 or base_index >= len(entries):
        return snap
    base = _restore_snapshot(entries, base_index)
    return snapshot_apply(base, snap.get("diff", {}))


def _build_snapshot_entry(graph, entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Формирует graph_snapshot для новой записи: full или diff."""
    full = _snapshot_from_graph(graph)
    total = len(full["nodes"]) + len(full["edges"])
    if total > FULL_SNAPSHOT_THRESHOLD and entries:
        # последняя запись с восстановимым снимком
        prev_full = _restore_snapshot(entries, len(entries) - 1)
        diff = snapshot_diff(prev_full, full)
        return {"format": "diff", "base_index": len(entries) - 1, "diff": diff}
    return {"format": "full", **full}

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"

app = FastAPI(
    title="Advisor OSRA API",
    description="Hybrid Wave-Semantic Reasoning Architecture (WSRA/OSRA) Enterprise Backend",
    version="3.0.0"
)


@app.middleware("http")
async def no_cache_static(request, call_next):
    """Запрет кеширования статики (чтобы свежие app.js/styles.css всегда применялись)."""
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response

# ------------------- Knowledge Graph State (персистентный, C1) -------------------
_graph_data = GraphStore.load()
nodes_store: List[str] = _graph_data["nodes"]
edges_store: List[list] = _graph_data["edges"]
offshore_store: set = set(_graph_data["offshore"])

# Вариант 1: нормализация и слияние дубликатов при старте (разовая операция)
_probe = SemanticProbe()
_nodes_clean, _edges_clean, _merge_stats, _groups = _probe.merge_duplicate_nodes(nodes_store, edges_store)
if _merge_stats["nodes_merged"] > 0:
    nodes_store = _nodes_clean
    edges_store = _edges_clean
    GraphStore.save({
        "nodes": nodes_store,
        "edges": edges_store,
        "offshore": sorted(offshore_store),
        "version": _graph_data.get("version", 0),
    })
    print(f"[Graph] Нормализация при старте: слито {_merge_stats['nodes_merged']} узлов, "
          f"рёбер было {len(_graph_data['edges'])} -> {len(edges_store)}")

# Вариант 1.5: очистка графа от шума (генерические предикаты, служебные узлы)
_nodes_clean2, _edges_clean2, _clean_stats = clean_graph(nodes_store, edges_store)
if _clean_stats["edges_removed"] > 0:
    nodes_store[:] = _nodes_clean2
    edges_store[:] = _edges_clean2
    GraphStore.save({
        "nodes": nodes_store,
        "edges": edges_store,
        "offshore": sorted(offshore_store),
        "version": _graph_data.get("version", 0),
    })
    print(f"[Graph] Очистка при старте: удалено рёбер {_clean_stats['edges_removed']}, "
          f"узлов {_clean_stats['nodes_removed']} (узлов {len(nodes_store)}, рёбер {len(edges_store)})")

# Вариант 2: онтологическое обогащение при старте (гео-правила, co-location)
_ontology = OntologyEngine()
_nodes_ont, _edges_ont, _ont_facts = _ontology.enrich(nodes_store, edges_store)
if _ont_facts:
    nodes_store[:] = _nodes_ont
    edges_store[:] = _edges_ont
    GraphStore.save({
        "nodes": nodes_store,
        "edges": edges_store,
        "offshore": sorted(offshore_store),
        "version": _graph_data.get("version", 0),
    })
    print(f"[Graph] Онтологическое обогащение при старте: +{len(_ont_facts)} фактов "
          f"(узлов {len(nodes_store)}, рёбер {len(edges_store)})")

# Авто-детекция офшорных юрисдикций (Cyprus, Cayman, BVI, ...)
_detected_offshore = _ontology.detect_offshore(nodes_store)
_new_offshore = _detected_offshore - offshore_store
if _new_offshore:
    offshore_store |= _new_offshore
    GraphStore.save({
        "nodes": nodes_store,
        "edges": edges_store,
        "offshore": sorted(offshore_store),
        "version": _graph_data.get("version", 0),
    })
    print(f"[Graph] Офшорные юрисдикции авто-определены: +{len(_new_offshore)}")


def persist_graph():
    """Сохраняет текущее состояние графа на диск."""
    GraphStore.save({
        "nodes": nodes_store,
        "edges": edges_store,
        "offshore": sorted(offshore_store),
        "version": _graph_data.get("version", 0),
    })


def add_triplets_to_graph(triplets: List[list], source_note: str = "user"):
    """Добавляет триплеты в граф (с фильтрацией шума). Возвращает (добавленные, общее число рёбер)."""
    triplets = clean_triplets(triplets)
    added = []
    for t in triplets:
        if not isinstance(t, (list, tuple)) or len(t) < 4:
            continue
        s, p, o = str(t[0]), str(t[1]), str(t[2])
        try:
            w = float(t[3])
        except (ValueError, TypeError):
            w = 0.5
        if s not in nodes_store:
            nodes_store.append(s)
        if o not in nodes_store:
            nodes_store.append(o)
        edge = [s, o, w, p]
        if edge not in edges_store:
            edges_store.append(edge)
            added.append({"subject": s, "predicate": p, "object": o,
                         "weight": w, "source": source_note})
    if added:
        persist_graph()
    return added, len(edges_store)


# ------------------- Request Models -------------------
class IngestRequest(BaseModel):
    document_text: str

class EnrichRequest(BaseModel):
    mode: str = "all"  # "ontology" | "hypotheses" | "all"

class InvestigateRequest(BaseModel):
    source: str
    destination: str

class ChatRequest(BaseModel):
    message: str
    force_scenario: Optional[str] = None

class VerifySolutionRequest(BaseModel):
    ledger_index: int

class UrlIngestRequest(BaseModel):
    url: str


# ------------------- Frontend (SPA) -------------------
@app.get("/")
def dashboard():
    return FileResponse(WEB_DIR / "index.html")

app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


# ------------------- API Endpoints -------------------
@app.get("/api/health")
def health():
    return {
        "system": "Advisor OSRA AGI Core",
        "status": "operational",
        "version": "3.0.0",
        "layers": ["S0", "S1", "S1.5", "S2", "S3", "Governance"],
        "graph_version": _graph_data.get("version", 0),
    }

@app.post("/api/ingest")
def ingest_document(req: IngestRequest):
    parser = LLMParser()
    triplets = GraphStore.text_to_triplets(req.document_text, parser)
    added, total_edges = add_triplets_to_graph(triplets, source_note="text")
    return {"status": "success", "triplets_added": added, "total_edges": total_edges}

# Фоновый менеджер задач ингестии
_ingest_worker = IngestWorker(add_triplets_to_graph)

@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    """
    A1: Загрузка локального файла (PDF/TXT/DOCX/CSV/JSON).
    Фоновая задача: текст -> LLM -> триплеты -> граф.
    Возвращает task_id для опроса /api/ingest_status/{task_id}.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не выбран")

    raw = await file.read()
    if len(raw) > 30 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Файл больше 30 МБ")

    task_id = _ingest_worker.submit_file(file.filename, raw)
    return {"status": "accepted", "task_id": task_id, "filename": file.filename}

@app.post("/api/upload_url")
def upload_url(req: UrlIngestRequest):
    """
    A2: Загрузка контента по URL (HTML/PDF/JSON/текст) -> LLM -> триплеты -> граф.
    Фоновая задача, возвращает task_id.
    """
    if not req.url.strip():
        raise HTTPException(status_code=400, detail="URL не может быть пустым")
    task_id = _ingest_worker.submit_url(req.url.strip())
    return {"status": "accepted", "task_id": task_id, "url": req.url}

@app.get("/api/ingest_status/{task_id}")
def ingest_status(task_id: str):
    return _ingest_worker.get_status(task_id)

@app.post("/api/investigate")
def investigate(req: InvestigateRequest):
    if req.source not in nodes_store or req.destination not in nodes_store:
        raise HTTPException(status_code=400, detail="Source or Destination node not found in Knowledge Graph.")

    continuum = KuramotoContinuumEngine(nodes_store, edges_store)
    continuum.step_rk4()
    ricci = continuum.offline_ricci_flow_consolidation()

    s3_goal = S3GoalHyperphasor(dimension=8)
    goal_check = s3_goal.goal_gate_resonance_check(
        [0.8, 0.6, 0.4, 0.9, 0.1, 0.2, 0.5, 0.7],
        [0.85, 0.55, 0.45, 0.88, 0.12, 0.22, 0.48, 0.72]
    )

    reasoner = SemanticReasoner(nodes_store, edges_store, offshore_store)
    decision_tree, theta = reasoner.build_decision_tree(req.source, req.destination)

    governance = GovernanceProvenanceEngine()
    audited_steps, final_verdict = governance.verify_policy_compliance(decision_tree, offshore_store)
    decision_tree["inference_steps"] = audited_steps
    decision_tree["final_verdict"] = final_verdict

    package = governance.create_decision_grade_package(
        query=f"{req.source} -> {req.destination}",
        decision_tree=decision_tree,
        physical_theta=list(continuum.theta.values()),
        goal_gate_status=goal_check
    )

    return {
        "status": "success",
        "ricci_flow": ricci,
        "goal_gate": goal_check,
        "provenance_package": package
    }

@app.post("/api/verify_solution")
def verify_solution(req: VerifySolutionRequest):
    """
    Пересчитывает решение из ledger-записи по сохранённому снимку графа
    и сверяет с записанным вердиктом/резонансом.
    """
    entries = _chat_agent.ledger.entries
    if req.ledger_index < 0 or req.ledger_index >= len(entries):
        raise HTTPException(status_code=404, detail="Запись не найдена")

    e = entries[req.ledger_index]
    payload = e.get("payload", {})
    snap = _restore_snapshot(entries, req.ledger_index)
    pkg = payload.get("provenance_package", {})
    sym = pkg.get("symbolic_proof", {})

    if not snap.get("nodes"):
        raise HTTPException(status_code=400, detail="В записи нет снимка графа")

    from core.backend import get_backend
    from core.reasoner import SemanticReasoner
    from core.governance import GovernanceProvenanceEngine

    try:
        backend = get_backend(os.environ.get("OSRA_BACKEND", "numpy"))
        field = backend.create_field(snap["nodes"], snap["edges"])
        for _ in range(8):
            backend.step_field(field)
        theta = field.theta if hasattr(field, "theta") else backend.get_phases(field)
        offshore_set = set(snap.get("offshore_entities", []))
        reasoner = SemanticReasoner(snap["nodes"], snap["edges"], offshore_set)
        tree, _ = reasoner.build_decision_tree(sym.get("source"), sym.get("destination"), theta=theta)

        # полный цикл как при ответе: governance прибавляет compliance-вердикт
        governance = GovernanceProvenanceEngine()
        audited, final_verdict = governance.verify_policy_compliance(tree, offshore_set)
        tree["inference_steps"] = audited
        tree["final_verdict"] = final_verdict
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ошибка пересчёта: {exc}")

    recorded = {
        "verdict": sym.get("final_verdict"),
        "R": sym.get("kuramoto_resonance"),
        "window": sym.get("oscilatory_active_window_size"),
        "paths": sym.get("total_paths"),
    }
    recomputed = {
        "verdict": tree.get("final_verdict"),
        "R": tree.get("kuramoto_resonance"),
        "window": tree.get("oscilatory_active_window_size"),
        "paths": tree.get("total_paths"),
    }

    return {
        "status": "ok",
        "recorded": recorded,
        "recomputed": recomputed,
        "match": recorded == recomputed,
        "ledger_hash": e.get("hash"),
    }

@app.get("/api/graph_backups")
def graph_backups():
    """Список авто-копий графа (защита от потери данных)."""
    return {"status": "ok", "backups": GraphStore.list_backups()}

@app.get("/api/state")
def get_graph_state():
    return {
        "nodes": nodes_store,
        "edges": [
            {"subject": e[0], "object": e[1], "weight": e[2], "predicate": e[3]}
            for e in edges_store
        ],
        "offshore_entities": list(offshore_store),
        "graph_version": _graph_data.get("version", 0),
    }

# Единый экземпляр чат-агента (стабильные ссылки на списки графа)
_chat_agent = AdvisorChatAgent(nodes_store, edges_store, offshore_store)


@app.post("/api/enrich")
def enrich_graph(req: EnrichRequest):
    """
    Варианты 2-3: обогащение графа.
    - mode="ontology": гео-правила + co-location.
    - mode="hypotheses": Kuramoto-резонанс + LLM-валидация.
    - mode="all" (по умолчанию): всё.
    """
    report = {"status": "ok", "mode": req.mode}

    if req.mode in ("clean", "all"):
        nodes_clean, edges_clean, clean_stats = clean_graph(nodes_store, edges_store)
        nodes_store[:] = nodes_clean
        edges_store[:] = edges_clean
        report["clean_stats"] = clean_stats

    if req.mode in ("ontology", "all"):
        ontology = OntologyEngine()
        nodes_store_new, edges_store_new, added_ontology = ontology.enrich(nodes_store, edges_store)
        nodes_store[:] = nodes_store_new
        edges_store[:] = edges_store_new
        report["ontology_added"] = len(added_ontology)
        report["ontology_facts"] = added_ontology[:10]

    if req.mode in ("hypotheses", "all"):
        gen = HypothesisGenerator(LLMClient())
        hyp_result = gen.add_hypotheses(nodes_store, edges_store)
        report["hypotheses_candidates"] = hyp_result["candidates_considered"]
        report["hypotheses_added"] = len(hyp_result["hypotheses_added"])
        report["hypotheses_facts"] = hyp_result["hypotheses_added"][:10]

    persist_graph()
    report["total_nodes"] = len(nodes_store)
    report["total_edges"] = len(edges_store)
    return report


@app.get("/api/audit_report")
def audit_report():
    """Аудит графа: статистика, дубликаты, изолированные узлы, пробелы."""
    probe = SemanticProbe()
    _, dedup_edges, dedup_stats, groups = probe.merge_duplicate_nodes(nodes_store, edges_store)

    isolated = [n for n in nodes_store if not any(e[0] == n or e[1] == n for e in edges_store)]

    # счётчики предикатов
    predicates = {}
    for e in edges_store:
        predicates[e[3]] = predicates.get(e[3], 0) + 1

    dup_groups = {k: v for k, v in groups.items() if len(v) > 1}

    return {
        "status": "ok",
        "total_nodes": len(nodes_store),
        "total_edges": len(edges_store),
        "isolated_nodes": isolated[:30],
        "isolated_count": len(isolated),
        "duplicate_groups": len(dup_groups),
        "duplicate_examples": {k: v[:4] for k, v in list(dup_groups.items())[:10]},
        "top_predicates": sorted(predicates.items(), key=lambda x: -x[1])[:15],
        "merge_stats": dedup_stats,
    }

@app.post("/api/chat")
def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Сообщение не может быть пустым.")
    try:
        result = _chat_agent.handle_message(req.message.strip(), force_scenario=req.force_scenario)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка агента: {e}")
    # сохраняем граф после возможных мутаций агентом
    persist_graph()

    # D1+D2: подписываем полный след в неизменяемый журнал
    ledger_payload = {
        "message": req.message.strip(),
        "steps": result.get("steps", []),
        "provenance_package": result.get("provenance_package"),
        "math_share": result.get("math_share"),
        "graph_snapshot": _build_snapshot_entry(result.get("graph", {}), _chat_agent.ledger.entries),
    }
    ledger_entry = _chat_agent.ledger.add_entry(ledger_payload)
    result["ledger_entry"] = {
        "index": ledger_entry["index"],
        "hash": ledger_entry["hash"],
        "signature": ledger_entry["signature"][:16] + "...",
        "timestamp": ledger_entry["timestamp"],
    }

    return {"status": "success", **result}

@app.get("/api/ledger")
def get_ledger():
    """Возвращает все записи журнала доказательств."""
    return {"entries": _chat_agent.ledger.entries,
            "public_key_pem": _chat_agent.ledger.public_key_pem.decode("utf-8")}

@app.get("/api/ledger/verify")
def verify_ledger():
    """Проверяет целостность цепочки и подписей."""
    return _chat_agent.ledger.verify()

@app.get("/api/ledger/export")
def export_ledger(format: str = "json", index: int = -1):
    """
    Экспорт журнала доказательств.
    format: json | txt
    index:  -1 = весь журнал, иначе конкретная запись.
    """
    entries = _chat_agent.ledger.entries
    if index >= 0:
        if index >= len(entries):
            raise HTTPException(status_code=404, detail="Запись не найдена")
        data = entries[index]
    else:
        data = entries

    if format == "txt":
        lines = ["ADVISOR OSRA — ЛЕДЖЕР ДОКАЗАТЕЛЬСТВ", "=" * 60]
        for e in data if isinstance(data, list) else [data]:
            p = e.get("payload", {}) or {}
            pkg = p.get("provenance_package") or {}
            sym = pkg.get("symbolic_proof") or {}
            lines.append(f"[#{e.get('index')}] {e.get('timestamp')}")
            lines.append(f"  Вопрос: {p.get('message', '')}")
            lines.append(f"  Вердикт: {sym.get('final_verdict', '—')}")
            lines.append(f"  Резонанс R: {sym.get('kuramoto_resonance', '—')}")
            lines.append(f"  Hash: {e.get('hash')}")
            lines.append(f"  Подпись: {e.get('signature', '')[:16]}...")
            lines.append("")
        return Response("\n".join(lines), media_type="text/plain; charset=utf-8")

    if format == "pdf":
        entries = data if isinstance(data, list) else [data]
        try:
            pdf_bytes = ledger_to_pdf(entries)
            return Response(
                pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": 'attachment; filename="ledger_audit.pdf"'},
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Ошибка генерации PDF: {exc}")

    return data

@app.get("/api/ledger/{index}/package")
def verification_package(index: int):
    """
    Единый пакет верификации записи:
    запись + снимок графа + физический след + подпись + публичный ключ.
    """
    entries = _chat_agent.ledger.entries
    if index < 0 or index >= len(entries):
        raise HTTPException(status_code=404, detail="Запись не найдена")
    e = entries[index]
    return {
        "entry": e,
        "graph_snapshot": _restore_snapshot(entries, index),
        "public_key_pem": _chat_agent.ledger.public_key_pem.decode("utf-8"),
        "verification": _chat_agent.ledger.verify(),
    }
