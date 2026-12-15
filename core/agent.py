import json
import os
import re
from typing import List, Dict, Any, Optional

from core.parser import LLMParser
from core.reasoner import SemanticReasoner
from core.s0_continuum import KuramotoContinuumEngine
from core.s3_hyperphasor import S3GoalHyperphasor
from core.governance import GovernanceProvenanceEngine
from core.s1_wals import S1WalsLanguageEngine
from core.llm import LLMClient
from core.engines import MathEngine, SemanticProbe
from core.ledger import CryptoLedger
from core.tools import AgentTools
from core.agent_loop import LLMAgent
from core.hypotheses import HypothesisGenerator
from core.ontology import OntologyEngine
from core.web_research import WebResearchPipeline
from core.causal_tracer import CausalTracer
from core.two_level_audit import two_level_audit
from core.backend import get_backend
from core.sensor import RegexSensor, LLMSensor
from core.scenarios import ScenarioRouter, compose_scenario_answer


# Нормализация гомоглифов кириллица<->латиница (А->A, Я->Ya, и т.д.)
_CYR2LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ы": "y", "э": "e", "ю": "yu", "я": "ya", "ъ": "", "ь": ""
}

def normalize_entities(text: str) -> str:
    out = []
    for ch in text.lower():
        if ch in _CYR2LAT:
            out.append(_CYR2LAT[ch])
        else:
            out.append(ch)
    return "".join(out)


class TaskParser:
    """
    Разбор вопроса на сущности (эвристика по графу + LLM при наличии ключа).
    """
    def __init__(self, nodes: List[str]):
        self.nodes = nodes
        self.llm = LLMClient()

    def parse(self, question: str) -> Dict[str, Any]:
        if self.llm.available:
            try:
                prompt = f"""
Parse the user question into an investigation task. Return JSON only:
{{
  "entities": [existing node names in the graph that are relevant],
  "new_entities": [entity names mentioned that are NOT in the graph],
  "action": "investigate" | "explain" | "search",
  "pair": {{"source": "X or null", "destination": "Y or null"}}
}}

Graph nodes: {self.nodes}
Question: {question}
"""
                text = self.llm.complete(prompt).strip()
                if text.startswith("```"):
                    text = text.split("```")[1]
                    if text.startswith("json"):
                        text = text[4:].strip()
                data = json.loads(text)
                data.setdefault("entities", [])
                data.setdefault("new_entities", [])
                data.setdefault("action", "investigate")
                data.setdefault("pair", {"source": None, "destination": None})
                src = data["pair"].get("source")
                dst = data["pair"].get("destination")
                if src not in self.nodes: src = None
                if dst not in self.nodes: dst = None
                data["pair"] = {"source": src, "destination": dst}
                return data
            except Exception:
                return self._heuristic(question)
        return self._heuristic(question)

    def _heuristic(self, question: str) -> Dict[str, Any]:
        norm_q = normalize_entities(question)
        tokens = re.findall(r"[a-z0-9]+", norm_q)
        found = []
        for n in self.nodes:
            norm_n = normalize_entities(n)
            if not norm_n:
                continue
            if len(norm_n) <= 3:
                if norm_n in tokens:
                    found.append(n)
            else:
                # длинные имена: подстрока в нормализованном тексте
                # (например, "quantum holdings" в "quantum holdings inc")
                if norm_n in norm_q:
                    found.append(n)
        seen = set()
        unique = []
        for n in found:
            if n not in seen:
                seen.add(n)
                unique.append(n)
        found = unique
        pair = {"source": found[0] if len(found) > 0 else None,
                "destination": found[1] if len(found) > 1 else (found[0] if found else None)}
        return {
            "entities": found,
            "new_entities": [],
            "action": "investigate" if found else "search",
            "pair": pair
        }


class IntentRouter:
    """
    B1: Роутер намерений.
    Определяет, что нужно сделать с вопросом: investigate / calculate / profile / compare / research.
    """
    def __init__(self):
        self.llm = LLMClient()

    def route(self, question: str) -> Dict[str, str]:
        # эвристика первична — она надёжнее LLM для явных ключевых слов
        heuristic = self._heuristic_route(question)
        if heuristic["intent"] != "investigate":
            return heuristic
        if not self.llm.available:
            return heuristic
        try:
            prompt = f"""
Classify the user question into exactly one intent. Return JSON only:
{{"intent": "investigate" | "calculate" | "profile" | "compare" | "research", "reason": "short explanation"}}

Rules:
- investigate: вопрос о связях/контроле/цепочках между двумя сущностями
- calculate: просьба «посчитать», «определить долю», «сколько процентов», «какая доля»
- profile: вопрос «что известно о X», «что такое X», «расскажи о X»
- compare: сравнение двух сущностей («сравни», «кто больше», «в чём разница»)
- research: нужны внешние данные/интернет («найди», «поищи», «что происходит в мире»)

Question: {question}
"""
            text = self.llm.complete(prompt, max_tokens=200).strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:].strip()
            data = json.loads(text)
            intent = data.get("intent", "investigate")
            if intent not in ("investigate", "calculate", "profile", "compare", "research"):
                intent = "investigate"
            return {"intent": intent, "reason": data.get("reason", "")}
        except Exception:
            return self._heuristic_route(question)

    def _heuristic_route(self, question: str) -> Dict[str, str]:
        q = question.lower()
        if any(w in q for w in ("посчитай", "посчитать", "сколько", "доля", "процент", "какая доля", "сколько процентов")):
            return {"intent": "calculate", "reason": "heuristic: math keywords"}
        if any(w in q for w in ("сравни", "сравнить", "разница", "кто больше", "отличия")):
            return {"intent": "compare", "reason": "heuristic: compare keywords"}
        if any(w in q for w in ("найди", "поищи", "поиск", "что происходит", "актуальное", "интернет")):
            return {"intent": "research", "reason": "heuristic: research keywords"}
        if any(w in q for w in ("что известно", "что такое", "расскажи о", "профиль", "кто такой", "информация о")):
            return {"intent": "profile", "reason": "heuristic: profile keywords"}
        return {"intent": "investigate", "reason": "heuristic: default"}


class WebResearchProvider:
    """
    Веб-поиск: генерация фактов через LLM.
    """
    def __init__(self):
        self.llm = LLMClient()

    def search(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        if not self.llm.available:
            return {"status": "mock", "sources": [], "text": "",
                    "note": "LLM API ключ отсутствует — веб-поиск пропущен (mock-режим)."}
        try:
            text = self.llm.complete(
                f"Research question: {query}\n"
                "Answer with factual statements only (no preamble)."
            )
            if not text.strip():
                return {"status": "empty", "sources": [], "text": "",
                        "note": "LLM вернул пустой результат поиска."}
            return {"status": "ok", "sources": [], "text": text,
                    "note": "Источник: генерация фактов через LLM (Mercury)."}
        except Exception as e:
            return {"status": "error", "sources": [], "text": "", "note": f"Ошибка поиска: {e}"}


class AdvisorChatAgent:
    """
    Чат-агент Advisor:
    вопрос -> Intent Router -> задача -> веб-поиск/математика/семантика ->
    граф -> семантический вывод -> аудит-след.
    """

    def __init__(self, nodes: List[str], edges: List[list], offshore: set):
        self.nodes = nodes
        self.edges = edges
        self.offshore = offshore
        self.parser = LLMParser()
        self.task_parser = TaskParser(self.nodes)
        self.intent_router = IntentRouter()
        self.web = WebResearchProvider()
        self.math = MathEngine(self.nodes, self.edges)
        self.probe = SemanticProbe()
        self.wals = S1WalsLanguageEngine({"parameter_81a": "SVO"})
        self.ledger = CryptoLedger()
        self.agent_tools = AgentTools(self.nodes, self.edges, self.offshore)
        self.agent_loop = LLMAgent(LLMClient(), self.agent_tools)
        self.hypotheses = HypothesisGenerator(LLMClient())
        self.ontology = OntologyEngine()
        self.research = WebResearchPipeline(self.nodes, self.edges, self.offshore)
        # узлы, «погашенные» противофазой после нарушений (Phase Invalidation)
        self.inhibited_nodes = set()
        # Backend-абстракция: "numpy" (наш) или "deepseek" (DeepSeek-проект)
        _backend_name = os.environ.get("OSRA_BACKEND", "numpy")
        try:
            self.backend = get_backend(_backend_name)
        except ValueError:
            self.backend = get_backend("numpy")
        # Sensor-абстракция: сенсоры внешнего мира
        self.sensors = [RegexSensor(), LLMSensor()]
        # Сценарии использования (бизнес-кейсы)
        self.scenario_router = ScenarioRouter()

    # ---------- внутренние шаги ----------
    def _ensure_node(self, name: str) -> str:
        name = str(name).strip()
        if name and name not in self.nodes:
            self.nodes.append(name)
        return name

    def _add_triplets(self, triplets: List[list], source_note: str) -> List[Dict]:
        added = []
        for t in triplets:
            if not isinstance(t, (list, tuple)) or len(t) < 3:
                continue
            s, p, o = str(t[0]), str(t[1]), str(t[2])
            try:
                w = float(t[3])
            except (ValueError, TypeError, IndexError):
                w = 0.5
            s = self._ensure_node(s)
            o = self._ensure_node(o)
            edge = [s, o, w, p]
            if edge not in self.edges:
                self.edges.append(edge)
                added.append({"subject": s, "predicate": p, "object": o,
                             "weight": w, "source": source_note})
        return added

    def _canonical_node(self, name: str) -> Optional[str]:
        """Возвращает канонический узел графа для имени (с учётом слияния дубликатов)."""
        target = SemanticProbe.normalize_entity(name)
        if not target:
            return None
        for n in self.nodes:
            if SemanticProbe.normalize_entity(n) == target:
                return n
        return None

    def _resolve_pair(self, pair: Dict, question: str, new_entities: List[str] = None) -> Optional[tuple]:
        """
        Определяет пару (src, dst) для расследования.
        Возвращает:
        - (src, dst) — пара найдена (в канонических именах графа)
        - ("__MISSING__", имя) — сущность упомянута, но отсутствует в графе
        - None — сущности не определены
        """
        src = pair.get("source")
        dst = pair.get("destination")
        new_entities = new_entities or []

        if not src or not dst:
            task = self.task_parser.parse(question)
            found = task.get("entities", [])
            missing = task.get("new_entities", []) or new_entities
            if len(found) >= 2:
                src, dst = found[0], found[1]
            elif len(found) == 1:
                src = found[0]
                # Если явно упомянута вторая сущность, которой нет в графе — не выдумываем!
                if missing and "связ" in question.lower() or missing and "связь" in question.lower():
                    return ("__MISSING__", missing[0])
                # иначе вопрос про одну сущность
                return None
            elif missing:
                return ("__MISSING__", missing[0])
            else:
                return None

        if not src or not dst or src == dst:
            return None

        def _has_data(node: str) -> bool:
            """Сущность «существует», только если у неё есть хотя бы одно ребро в графе."""
            canon = self._canonical_node(node)
            if canon is None:
                return False
            return any(e[0] == canon or e[1] == canon for e in self.edges)

        # СУЩЕСТВЕННО: не выдумываем пару из сущностей без данных.
        canon_src = self._canonical_node(src)
        canon_dst = self._canonical_node(dst)

        if canon_src is None or not _has_data(src):
            return ("__MISSING__", src) if src in (new_entities or []) else None
        if canon_dst is None or not _has_data(dst):
            return ("__MISSING__", dst)

        # возвращаем канонические имена (учёт слияния дубликатов)
        return canon_src, canon_dst

    def _run_reasoning(self, src: str, dst: str, question: str = None) -> Dict[str, Any]:
        """Запускает полный контур рассуждения (S0+S2+Governance) и возвращает результат."""
        continuum = self.backend.create_field(self.nodes, self.edges)
        # Phase Invalidation: узлы, ранее погашенные противофазой после нарушений
        for node in self.inhibited_nodes:
            continuum.phase_invalidation(node)
        for _ in range(8):
            self.backend.step_field(continuum)
        ricci = self.backend.ricci_flow(continuum)

        reasoner = SemanticReasoner(self.nodes, self.edges, self.offshore)
        # фазы считаются один раз (S0) и передаются в резонер
        decision_tree, theta = reasoner.build_decision_tree(src, dst, theta=continuum.theta)

        governance = GovernanceProvenanceEngine()
        audited_steps, final_verdict = governance.verify_policy_compliance(
            decision_tree, self.offshore, edges=self.edges)
        decision_tree["inference_steps"] = audited_steps
        decision_tree["final_verdict"] = final_verdict

        # S3: Goal Hyperphasor из ЗАПРОСА (настоящие эмбеддинги)
        s3 = S3GoalHyperphasor(dimension=8)
        plan_vector = s3.encode_from_text(f"{src} {dst}")
        goal_vector = s3.encode_from_text(question) if question else plan_vector
        goal_gate = s3.goal_gate_resonance_check(plan_vector, goal_vector, threshold=0.35)

        # БЛОКИРОВКА: если цель расходится с планом — не выдаём «уверенный» ответ
        if not goal_gate["approved"]:
            decision_tree["goal_gate_inhibited"] = True
            final_verdict = "GOAL_GATE_INHIBITED"

        # L1-аудит: каузальная трассировка резонанса
        causal_trace = None
        phase_locks = None
        otsu_threshold = None
        try:
            active_window = decision_tree.get("active_window") or list(self.nodes)
            # узлы доказательства: ВСЕ уникальные узлы путей, отсортированы
            # по частоте встречаемости (самые важные), до 15
            freq = {}
            for s in decision_tree.get("inference_steps", []):
                for node in s.get("path", []):
                    freq[node] = freq.get(node, 0) + 1
            proof_nodes = [n for n, _ in sorted(freq.items(), key=lambda x: -x[1])[:15]]
            tracer = CausalTracer(self.nodes, self.edges)
            causal_trace = tracer.run(src, dst, active_window=active_window,
                                      proof_nodes=proof_nodes)

            # мост физика→семантика: N:M locks + кандидаты с Otsu-порогом
            from core.phase_locking import find_nm_locks, resonance_candidates, otsu_threshold as _otsu
            phase_locks = find_nm_locks(theta, active_window, existing_edges=self.edges)
            candidates = resonance_candidates(theta, active_window, self.edges, min_R=0.80)
            if candidates:
                otsu_threshold = _otsu([c["delta_theta"] for c in candidates])
            decision_tree["phase_locks_count"] = len(phase_locks)
            decision_tree["resonance_candidates_count"] = len(candidates)
            decision_tree["otsu_threshold"] = round(otsu_threshold, 4) if otsu_threshold is not None else None

            # ВЛИТИЕ PHYSICS: кандидаты N:M (без прямого ребра) становятся
            # гипотезами в графе (вес-гипотеза 0.35, источник hypothesis),
            # после чего резонер пересчитывает дерево с учётом этих связей.
            if phase_locks and len(phase_locks) <= 15:
                for lock in phase_locks[:10]:
                    s, o = lock["subject"], lock["object"]
                    if s not in self.nodes:
                        self.nodes.append(s)
                    if o not in self.nodes:
                        self.nodes.append(o)
                    edge = [s, o, 0.35, "hypothesis_phase_lock"]
                    if edge not in self.edges:
                        self.edges.append(edge)
                decision_tree, theta = reasoner.build_decision_tree(
                    src, dst, theta=theta)
                audited_steps, final_verdict = governance.verify_policy_compliance(
                    decision_tree, self.offshore, edges=self.edges)
                decision_tree["inference_steps"] = audited_steps
                decision_tree["final_verdict"] = final_verdict
        except Exception as e:
            causal_trace = {"error": str(e)[:120]}

        # Двухуровневый аудит: резонансный отпечаток vs дерево доказательства
        two_level = two_level_audit(decision_tree, causal_trace, src, dst)
        decision_tree["two_level_audit"] = two_level

        package = governance.create_decision_grade_package(
            query=f"{src} -> {dst}",
            decision_tree=decision_tree,
            physical_theta=continuum.theta,
            goal_gate_status=goal_gate,
            solver_params={"dt": 0.05, "steps": 8, "K0": 3.0,
                           "engine": f"Kuramoto_{self.backend.name}_Continuum"},
            homeostasis=dict(continuum.homeostasis),
            causal_trace=causal_trace,
            phases_hash=self.backend.hash_phases(continuum),
        )
        return {
            "decision_tree": decision_tree,
            "package": package,
            "final_verdict": final_verdict,
            "goal_gate": goal_gate,
            "ricci": ricci,
            "causal_trace": causal_trace,
            "phase_locks": phase_locks,
        }

    # ---------- главный вход ----------
    def handle_message(self, question: str, force_scenario: str = None) -> Dict[str, Any]:
        steps: List[Dict[str, Any]] = []

        # 1. Разбор задачи и роутер намерений
        task = self.task_parser.parse(question)
        intent = self.intent_router.route(question)
        steps.append({"step": "task_parse", "detail": task})
        steps.append({"step": "intent_router", "detail": intent})

        # Сценарий использования (для всех веток); возможно принудительный
        if force_scenario:
            from core.scenarios import SCENARIOS
            if force_scenario not in SCENARIOS:
                return {
                    "answer": f"⚠️ Неизвестный сценарий: `{force_scenario}`. Доступны: {', '.join(SCENARIOS)}",
                    "steps": steps,
                    "provenance_package": None,
                    "graph": self._graph_snapshot(),
                }
            scenario = {"scenario": force_scenario, "reason": "forced"}
        else:
            scenario = self.scenario_router.route(question)
        steps.append({"step": "scenario", "detail": scenario})
        if scenario["scenario"] == "monitoring":
            return self._handle_monitoring(question, steps)

        # 2. Если research — полноценный агентный цикл с инструментами
        research_note = None
        ingested_from_web = []
        research_raw_text = None
        new_entities = task.get("new_entities", [])
        do_research = intent["intent"] == "research" or (new_entities and intent["intent"] == "profile")
        agent_calls = []
        if do_research:
            agent_result = self.agent_loop.run(question)
            agent_calls = agent_result.get("calls", [])
            research_raw_text = agent_result.get("answer")
            research_note = "Агентный цикл с инструментами (web_search/fetch_url/graph_*)" if agent_calls else None
            # ВАЖНО: вызовы graph_entity НЕ создают узлы в графе.
            # Узлы появляются только через add_fact/триплеты (реальные данные).
            steps.append({"step": "agent_loop", "calls": agent_calls,
                          "answer_length": len(research_raw_text or "")})

        # 3. Обработка по намерению
        if intent["intent"] == "research":
            steps.append({"step": "pair_resolution", "detail": "research mode"})
            if agent_calls:
                # Ответ агента с реальным поиском
                header = f"## 🔎 Агентное исследование\n\n*Использованы инструменты: {', '.join(c['tool'] for c in agent_calls[:5])}*\n\n"
                return {
                    "answer": header + (research_raw_text or "Агент не дал ответа."),
                    "steps": steps,
                    "provenance_package": None,
                    "agent_calls": agent_calls,
                    "graph": self._graph_snapshot(),
                }
            return {
                "answer": self._compose_research_answer(question, research_note, ingested_from_web, research_raw_text),
                "steps": steps,
                "provenance_package": None,
                "graph": self._graph_snapshot(),
            }

        if intent["intent"] == "calculate":
            return self._handle_calculate(question, task, steps, research_note, ingested_from_web)

        resolved = self._resolve_pair(task.get("pair", {}), question, task.get("new_entities", []))

        if intent["intent"] == "profile":
            entities = task.get("entities", []) + task.get("new_entities", [])
            if entities:
                return self._handle_profile(entities[0], steps, research_note, ingested_from_web)

        if intent["intent"] == "compare":
            entities = task.get("entities", []) + task.get("new_entities", [])
            if len(entities) >= 2:
                return self._handle_compare(entities[0], entities[1], steps)

        # Сущность упомянута, но отсутствует в графе
        research_attempted = False
        if isinstance(resolved, tuple) and resolved[0] == "__MISSING__":
            missing = resolved[1]
            steps.append({"step": "missing_entity", "entity": missing})

            # LLM-driven веб-исследование: LLM генерирует поисковые запросы ->
            # реальный поиск по вебу -> парсинг сниппетов в триплеты -> граф.
            quick_note = None
            quick_added = []
            try:
                res_result = self.research.run(question, missing_entity=missing)
                quick_added = res_result["added"]
                quick_note = "; ".join(res_result["notes"])
                research_attempted = True
            except Exception as e:
                quick_note = f"Веб-исследование недоступно: {str(e)[:100]}"
            steps.append({"step": "entity_research", "entity": missing,
                          "ingested": len(quick_added), "note": quick_note})

            # повторно пробуем определить пару — сущность могла появиться в графе
            resolved2 = self._resolve_pair(task.get("pair", {}), question, task.get("new_entities", []))
            if isinstance(resolved2, tuple) and resolved2[0] == "__MISSING__":
                return {
                    "answer": (
                        f"⚠️ Сущность `{missing}` отсутствует в графе знаний, "
                        "и веб-поиск не дал подтверждённых данных о связи с "
                        "`FirstSentience`.\n\n"
                        "**Вердикт: нельзя утверждать связь — данных нет.**\n\n"
                        f"*{quick_note or 'Поиск ничего подходящего не нашёл.'}*"
                    ),
                    "steps": steps,
                    "provenance_package": None,
                    "graph": self._graph_snapshot(),
                }
            if resolved2 is None:
                return {
                    "answer": (
                        f"ℹ️ Сущность `{missing}` добавлена в граф из внешних источников.\n\n"
                        f"*{quick_note or ''}*"
                    ),
                    "steps": steps,
                    "provenance_package": None,
                    "graph": self._graph_snapshot(),
                }
            resolved = resolved2

        if resolved is None:
            steps.append({"step": "pair_resolution", "detail": "сущности не определены"})
            return {
                "answer": (
                    "⚠️ Не удалось определить сущности для расследования.\n\n"
                    f"**Доступные узлы:** `{'`, `'.join(self.nodes[:20])}`\n\n"
                    "Например: «Есть ли скрытый контроль **A** над **Ya** через офшоры?» "
                    "или загрузите документ/URL, чтобы расширить граф."
                ),
                "steps": steps,
                "provenance_package": None,
                "graph": self._graph_snapshot(),
            }

        src, dst = resolved
        steps.append({"step": "pair_resolution", "source": src, "destination": dst})

        # 4. Полный контур рассуждения + математика
        reasoning = self._run_reasoning(src, dst, question=question)
        steps.append({"step": "reasoning", "verdict": reasoning["final_verdict"],
                      "hash": reasoning["package"]["decision_grade_ledger_hash"],
                      "paths": len(reasoning["decision_tree"]["inference_steps"]),
                      "kuramoto_resonance": reasoning["decision_tree"].get("kuramoto_resonance")})

        # Phase Invalidation: гасим узлы, участвующие в нарушающих путях,
        # чтобы при следующих запусках их резонанс был подавлен.
        if reasoning["final_verdict"] == "VIOLATION":
            for step in reasoning["decision_tree"]["inference_steps"]:
                if step.get("compliance_verdict") == "VIOLATION":
                    for node in step["path"]:
                        self.inhibited_nodes.add(node)

        # Авто-обогащение при NO_PATH (часть ОСНОВНОГО шага, не fallback):
        # 1) сначала физический генератор гипотез (Kuramoto-резонанс + LLM-валидация);
        # 2) затем LLM-driven веб-исследование (если ещё не выполнялось).
        if reasoning["final_verdict"] == "NO_PATH":
            enriched = False
            try:
                hyp_result = self.hypotheses.add_hypotheses(self.nodes, self.edges)
                if hyp_result.get("hypotheses_added"):
                    steps.append({"step": "auto_hypotheses",
                                  "added": len(hyp_result["hypotheses_added"]),
                                  "candidates": hyp_result["candidates_considered"]})
                    reasoning = self._run_reasoning(src, dst, question=question)
                    steps.append({"step": "reasoning_after_enrich",
                                  "verdict": reasoning["final_verdict"],
                                  "paths": len(reasoning["decision_tree"]["inference_steps"])})
                    enriched = True
            except Exception as e:
                steps.append({"step": "auto_hypotheses", "error": str(e)[:100]})

            if not enriched and not research_attempted:
                try:
                    web_result = self.research.run(question)
                    if web_result["added"]:
                        steps.append({"step": "web_research_auto",
                                      "queries": web_result["queries"],
                                      "added": len(web_result["added"]),
                                      "snippets": web_result["snippets_found"]})
                        reasoning = self._run_reasoning(src, dst, question=question)
                        steps.append({"step": "reasoning_after_web",
                                      "verdict": reasoning["final_verdict"],
                                      "paths": len(reasoning["decision_tree"]["inference_steps"])})
                        enriched = True
                except Exception as e:
                    steps.append({"step": "web_research_auto", "error": str(e)[:100]})

        share = self.math.compute_share(src, dst)

        # 5. Сценарий использования -> LLM-композиция ответа
        tree = reasoning["decision_tree"]
        causal_trace = (reasoning.get("causal_trace") or {}).get("perturbation", {})
        _data = {
            "query": question,
            "source": src,
            "destination": dst,
            "verdict": reasoning["final_verdict"],
            "resonance_R": tree.get("kuramoto_resonance"),
            "active_window_size": tree.get("oscilatory_active_window_size"),
            "paths": [
                {"path": s.get("path", []), "weight": s.get("cumulative_weight")}
                for s in tree.get("inference_steps", [])
            ],
            "total_share_pct": round(share["total_share"] * 100, 2) if share["paths_found"] else None,
            "causal_top_nodes": [x.get("node") for x in causal_trace.get("top_causal_nodes", [])],
            "two_level_audit": tree.get("two_level_audit"),
            "goal_gate": reasoning.get("goal_gate", {}).get("status"),
            "hash": reasoning["package"].get("decision_grade_ledger_hash"),
        }
        answer = compose_scenario_answer(scenario["scenario"], question, _data)
        return {
            "answer": answer,
            "steps": steps,
            "provenance_package": reasoning["package"],
            "math_share": share,
            "graph": self._graph_snapshot(),
        }

    def _handle_monitoring(self, question: str, steps: List[Dict]) -> Dict[str, Any]:
        """Мониторинг: diff графа между последними записями ledger."""
        entries = self.ledger.entries
        steps.append({"step": "monitoring", "detail": f"entries={len(entries)}"})
        if len(entries) < 2:
            return {
                "answer": (
                    "Пока недостаточно истории для мониторинга: нужно минимум "
                    "две записанные сессии. Задайте ещё пару вопросов в чате."
                ),
                "steps": steps,
                "provenance_package": None,
                "graph": self._graph_snapshot(),
            }
        try:
            from core.snapshot_diff import restore_from_ledger, snapshot_diff
            cur = restore_from_ledger(entries, -1)
            prev = restore_from_ledger(entries, -2)
        except Exception as e:
            return {
                "answer": f"Ошибка восстановления снимков: {str(e)[:120]}",
                "steps": steps,
                "provenance_package": None,
                "graph": self._graph_snapshot(),
            }
        diff = snapshot_diff(prev, cur)
        data = {
            "query": question,
            "source": "—",
            "destination": "—",
            "verdict": "MONITORING",
            "resonance_R": None,
            "active_window_size": None,
            "paths": [],
            "total_share_pct": None,
            "causal_top_nodes": [],
            "two_level_audit": None,
            "goal_gate": None,
            "hash": entries[-1].get("hash", ""),
            "diff_summary": {
                "added_nodes": diff["added_nodes"][:15],
                "removed_nodes": diff["removed_nodes"][:15],
                "added_edges": diff["added_edges"][:15],
                "removed_edges": diff["removed_edges"][:15],
                "added_offshore": diff["added_offshore"],
                "removed_offshore": diff["removed_offshore"],
            },
        }
        answer = compose_scenario_answer("monitoring", question, data)
        return {
            "answer": answer,
            "steps": steps,
            "provenance_package": None,
            "graph": self._graph_snapshot(),
        }

    # ---------- обработчики намерений ----------
    def _handle_calculate(self, question, task, steps, research_note, ingested_from_web):
        resolved = self._resolve_pair(task.get("pair", {}), question, task.get("new_entities", []))
        if isinstance(resolved, tuple) and resolved[0] == "__MISSING__":
            return {
                "answer": (
                    f"⚠️ Сущность `{resolved[1]}` отсутствует в графе знаний. "
                    "Задайте вопрос «Найди информацию о ...» или загрузите документ, "
                    "чтобы добавить её, затем повторите расчёт."
                ),
                "steps": steps,
                "provenance_package": None,
                "graph": self._graph_snapshot(),
            }
        if resolved is None:
            return {
                "answer": "⚠️ Для расчёта доли укажите две сущности: например «**Какова доля контроля A в Ya?**»",
                "steps": steps,
                "provenance_package": None,
                "graph": self._graph_snapshot(),
            }
        src, dst = resolved
        share = self.math.compute_share(src, dst)
        steps.append({"step": "math_calculation", "source": src, "destination": dst,
                      "total_share": share["total_share"], "paths": share["paths_found"]})
        answer = self._compose_calculate_answer(src, dst, share)
        return {
            "answer": answer,
            "steps": steps,
            "provenance_package": None,
            "math_share": share,
            "graph": self._graph_snapshot(),
        }

    def _handle_profile(self, entity, steps, research_note, ingested_from_web):
        steps.append({"step": "entity_profile", "entity": entity})
        return {
            "answer": self._compose_entity_profile(entity, research_note, ingested_from_web),
            "steps": steps,
            "provenance_package": None,
            "graph": self._graph_snapshot(),
        }

    def _handle_compare(self, e1, e2, steps):
        steps.append({"step": "entity_compare", "entities": [e1, e2]})
        outgoing1 = [e for e in self.edges if e[0] == e1]
        incoming1 = [e for e in self.edges if e[1] == e1]
        outgoing2 = [e for e in self.edges if e[0] == e2]
        incoming2 = [e for e in self.edges if e[1] == e2]
        lines = [f"## 🔄 Сравнение: `{e1}` vs `{e2}`", ""]
        for name, ent, out, inc in (("Первый", e1, outgoing1, incoming1), ("Второй", e2, outgoing2, incoming2)):
            lines.append(f"**{name} — `{ent}`:**")
            lines.append(f"- Исходящих связей: {len(out)}")
            lines.append(f"- Входящих связей: {len(inc)}")
            if out[:3]:
                lines.append("  Примеры: " + "; ".join(f"`{s}` --{p}--> `{o}`" for s, o, _, p in out[:3]))
            lines.append("")
        share = self.math.compute_share(e1, e2)
        lines.append(f"**Доля контроля `{e1}` над `{e2}`:** {share['total_share'] * 100:.2f}% ({share['paths_found']} путей)")
        return {
            "answer": "\n".join(lines),
            "steps": steps,
            "provenance_package": None,
            "graph": self._graph_snapshot(),
        }

    # ---------- композиция ответов ----------
    def _compose_investigate_answer(self, question, src, dst, reasoning, share, research_note, ingested_from_web) -> str:
        verdict = reasoning["final_verdict"]
        tree = reasoning["decision_tree"]
        lines = []
        lines.append(f"**Вопрос:** {question}")
        lines.append("")
        lines.append(f"**Расследование:** `{src}` → `{dst}`")
        resonance = tree.get("kuramoto_resonance")
        if resonance is not None:
            lines.append(f"**Осцилляторный резонанс (S0/Kuramoto):** R = `{resonance}`")
        if research_note:
            lines.append(f"*{research_note}*")
        if ingested_from_web:
            lines.append(f"_Из веб-источников добавлено {len(ingested_from_web)} триплетов._")
        lines.append("")

        if verdict == "VIOLATION":
            lines.append(f"## Вердикт: ⚠️ {verdict}")
            lines.append("Обнаружена цепочка, нарушающая правило комплаенса:")
            for step in tree["inference_steps"]:
                if step["compliance_verdict"] == "VIOLATION":
                    lines.append(f"- `{' → '.join(step['path'])}` | вес {step['cumulative_weight']} | "
                                 f"фаза R={step['phase_order_param']} | правило: {step['policy_rule']}")
        elif verdict in ("OK", "COMPLIANT"):
            lines.append(f"## Вердикт: ✅ {verdict}")
            lines.append("Проверенные цепочки не нарушают политики:")
            for step in tree["inference_steps"]:
                lines.append(f"- `{' → '.join(step['path'])}` | правило: {step['policy_rule']}")
        elif verdict == "INSUFFICIENT_DATA":
            lines.append(f"## Вердикт: ⚠️ {verdict}")
            lines.append(
                "Недостаточно данных для уверенного вывода о связи.\n"
                f"У сущности `{src}` / `{dst}` слишком мало зафиксированных связей "
                f"(степени {tree.get('degree_source')}/{tree.get('degree_destination')}).\n"
                "Загрузите документы или выполните поиск, чтобы расширить граф."
            )
        else:
            lines.append(f"## Вердикт: ❓ {verdict}")
            lines.append("Связь между узлами не найдена в текущем графе.")

        if share["paths_found"] > 0:
            lines.append("")
            lines.append(f"**Математический прозвон:** суммарная доля `{src}` в `{dst}` = "
                         f"**{share['total_share'] * 100:.2f}%** ({share['paths_found']} путей)")
            for d in share["details"][:3]:
                lines.append(f"- `{' → '.join(d['path'])}` = {d['formula']} = {d['product'] * 100:.2f}%")

        lines.append("")
        lines.append(f"**Decision-Grade хэш:** `{reasoning['package']['decision_grade_ledger_hash']}`")
        narrative = self.wals.verbalize_audit_trace(tree["inference_steps"])
        if narrative:
            lines.append("")
            lines.append(f"*Аудит-нарратив: {narrative}*")
        return "\n".join(lines)

    def _compose_calculate_answer(self, src, dst, share) -> str:
        lines = [f"## 🧮 Расчёт доли контроля: `{src}` → `{dst}`", ""]
        if share["paths_found"] == 0:
            lines.append("Прямых или косвенных связей в графе не найдено.")
            return "\n".join(lines)
        lines.append(f"Найдено путей: **{share['paths_found']}**")
        lines.append("")
        lines.append("| Путь | Формула | Доля |")
        lines.append("|---|---|---|")
        for d in share["details"][:8]:
            lines.append(f"| `{' → '.join(d['path'])}` | {d['formula']} | {d['product'] * 100:.2f}% |")
        lines.append("")
        lines.append(f"**Итоговая доля: {share['total_share'] * 100:.2f}%**")
        return "\n".join(lines)

    def _compose_entity_profile(self, entity, research_note, ingested_from_web) -> str:
        lines = [f"## 📇 Профиль сущности: `{entity}`", ""]
        if research_note:
            lines.append(f"*{research_note}*")
        if ingested_from_web:
            lines.append(f"_Из веб-источников добавлено {len(ingested_from_web)} триплетов._")
            lines.append("")
        outgoing = [e for e in self.edges if e[0] == entity]
        incoming = [e for e in self.edges if e[1] == entity]
        if not outgoing and not incoming:
            lines.append("В графе знаний пока нет связей для этой сущности.")
            lines.append("Загрузите документ/URL или задайте вопрос о другой сущности.")
            return "\n".join(lines)
        if outgoing:
            lines.append("**Исходящие связи:**")
            for s, o, w, p in outgoing[:12]:
                lines.append(f"- `{entity}` --{p}--> `{o}` (вес {w})")
            lines.append("")
        if incoming:
            lines.append("**Входящие связи:**")
            for s, o, w, p in incoming[:12]:
                lines.append(f"- `{s}` --{p}--> `{entity}` (вес {w})")
            lines.append("")
        if entity in self.offshore:
            lines.append("🚩 **Внимание:** сущность входит в список офшорных/подозрительных.")
        return "\n".join(lines)

    def _compose_research_answer(self, question, research_note, ingested_from_web, raw_text=None) -> str:
        lines = [f"## 🔎 Исследование: {question}", ""]
        if research_note:
            lines.append(f"*{research_note}*")
        if ingested_from_web:
            lines.append(f"В граф добавлено **{len(ingested_from_web)}** триплетов из внешних источников:")
            for item in ingested_from_web[:8]:
                lines.append(f"- `{item['subject']}` --{item['predicate']}--> `{item['object']}` (вес {item['weight']})")
        elif raw_text:
            lines.append("**Сводка из внешних источников:**")
            lines.append("")
            lines.append(raw_text[:1200])
        else:
            lines.append("Внешние данные не были получены. Проверьте наличие LLM API ключа.")
        return "\n".join(lines)

    def _graph_snapshot(self) -> Dict[str, Any]:
        return {"nodes": list(self.nodes), "edges": [list(e) for e in self.edges],
                "offshore_entities": sorted(self.offshore)}
