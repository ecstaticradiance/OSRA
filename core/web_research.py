import json
from typing import List, Dict, Any

from core.llm import LLMClient
from core.tools import AgentTools
from core.parser import LLMParser
from core.filters import clean_triplets
from core.sensor.llm_sensor import LLMSensor


class WebResearchPipeline:
    """
    LLM-driven веб-исследование:

    1. LLM анализирует вопрос/недостающую сущность и генерирует поисковые запросы.
    2. Выполняем РЕАЛЬНЫЙ поиск по вебу (Wikipedia + Google News RSS / Tavily).
    3. LLM-парсер превращает сниппеты в триплеты.
    4. Фильтр шума (clean_triplets).
    5. Триплеты добавляются в граф (source=web_research).
    """

    def __init__(self, nodes: List[str], edges: List[list], offshore: set):
        self.llm = LLMClient()
        self.tools = AgentTools(nodes, edges, offshore)
        self.parser = LLMParser()
        self.sensor = LLMSensor()
        self.nodes = nodes
        self.edges = edges

    # ---------- 1. Генерация поисковых запросов через LLM ----------
    def build_queries(self, question: str, missing_entity: str = None) -> List[str]:
        if not self.llm.available:
            # fallback: простые запросы без LLM
            base = missing_entity or question
            return [base, f"{base} компания юрисдикция"]

        prompt = f"""
You are a research strategist. Generate up to 3 short web search queries (English or Russian)
that would provide factual information to answer the question.
Output ONLY JSON: {{"queries": ["...", "..."]}}
Question: {question}
Missing entity: {missing_entity or 'none'}
"""
        try:
            text = self.llm.complete(prompt, max_tokens=300).strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:].strip()
            data = json.loads(text)
            queries = [q for q in data.get("queries", []) if q.strip()]
            return queries[:3]
        except Exception:
            base = missing_entity or question
            return [base, f"{base} legal structure"]

    # ---------- 2. Поиск по вебу ----------
    def search_batch(self, queries: List[str], max_results_per_query: int = 3) -> List[Dict[str, str]]:
        snippets = []
        for q in queries:
            res = self.tools.web_search(q, max_results_per_query)
            for item in res.get("results", []):
                snippets.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("snippet", ""),
                })
        return snippets

    # ---------- 3-5. Парсинг + фильтр + добавление в граф ----------
    def ingest_snippets(self, snippets: List[Dict[str, str]], max_chars: int = 2500) -> Dict[str, Any]:
        added = []
        notes = []
        if not snippets:
            return {"added": added, "notes": ["Поиск не дал результатов."]}

        # объединяем сниппеты осмысленными кусками
        combined = " ".join(s["snippet"] for s in snippets if s.get("snippet"))
        if not combined.strip():
            return {"added": added, "notes": ["Сниппеты пустые."]}

        for chunk_start in range(0, len(combined), max_chars):
            chunk = combined[chunk_start:chunk_start + max_chars]
            # через Sensor-абстракцию (LLM + верификация цитат)
            facts = self.sensor.extract(chunk)
            for fact in facts:
                accepted, conf = self.sensor.verify(fact)
                if not accepted:
                    continue
                s, p, o = fact.subject, fact.predicate, fact.object
                w = round(fact.weight * conf, 4)
                if s not in self.nodes:
                    self.nodes.append(s)
                if o not in self.nodes:
                    self.nodes.append(o)
                edge = [s, o, w, p]
                if edge not in self.edges:
                    self.edges.append(edge)
                    added.append({"subject": s, "predicate": p, "object": o,
                                 "weight": w, "source": "web_research"})
        notes.append(f"Добавлено триплетов: {len(added)}")
        return {"added": added, "notes": notes}

    # ---------- Полный конвейер ----------
    def run(self, question: str, missing_entity: str = None) -> Dict[str, Any]:
        queries = self.build_queries(question, missing_entity)
        snippets = self.search_batch(queries)
        ingest = self.ingest_snippets(snippets)

        return {
            "status": "ok",
            "queries": queries,
            "snippets_found": len(snippets),
            "added": ingest["added"],
            "notes": ingest["notes"],
        }
