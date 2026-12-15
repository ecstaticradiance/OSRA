"""
Сценарии использования (бизнес-кейсы) через промпты к LLM.

Каждый сценарий:
  1. определяется ScenarioRouter по тексту вопроса;
  2. получает ПРОВЕРЕННЫЕ данные (вердикт, пути, доли, резонанс,
     causal trace, граф) из ядра OSRA;
  3. LLM только СТИЛИЗУЕТ/РЕЗЮМИРУЕТ эти данные — не добавляет фактов.
"""
import json
from typing import Dict, Any, List

from core.llm import LLMClient

SCENARIOS = [
    "aml_check",          # проверка отмывания/скрытого контроля
    "due_diligence",      # комплексная проверка контрагента
    "ownership_chain",    # цепочка владения / бенефициары
    "compare_entities",   # сравнение двух сущностей
    "compliance_report",  # отчёт для регулятора
    "monitoring",         # мониторинг изменений/рисков
    "generic",            # универсальное расследование
]

# Эвристические ключи для быстрого маршрута
_HEURISTIC_MAP = [
    ("aml_check", ("отмыв", "aml", "скрытый контроль", "офшор", "сомнительн", "санкцион")),
    ("due_diligence", ("проверь контрагент", "due diligence", "due_diligence", "проверка контрагента", "риск сделки")),
    ("ownership_chain", ("цепочк", "бенефициар", "кто владеет", "владение", "контроль акциями", "shareholder chain")),
    ("compare_entities", ("сравни", "сравнить", "разница", "кто больше", "отличия", "vs")),
    ("compliance_report", ("отчёт", "отчет", "для регулятора", "от", "заключение", "документ")),
    ("monitoring", ("мониторинг", "изменени", "изменил", "что изменилось",
                    "динамик", "риски", "следи", "история изменений",
                    "версии графа", "сравни версии")),
]


class ScenarioRouter:
    """Определяет сценарий использования по вопросу."""

    def __init__(self):
        self.llm = LLMClient()

    def route(self, question: str) -> Dict[str, str]:
        heuristic = self._heuristic(question)
        if heuristic["scenario"] != "generic":
            return heuristic
        if not self.llm.available:
            return heuristic
        try:
            prompt = f"""
Classify the user request into exactly one business scenario. Return JSON only:
{{"scenario": "aml_check" | "due_diligence" | "ownership_chain" | "compare_entities" | "compliance_report" | "monitoring" | "generic",
 "reason": "short explanation"}}

Scenarios:
- aml_check: проверка на отмывание/скрытый контроль/офшорные цепочки
- due_diligence: комплексная проверка контрагента перед сделкой
- ownership_chain: цепочка владения, бенефициары, кто контролирует
- compare_entities: сравнение двух сущностей
- compliance_report: подготовка отчёта/заключения для регулятора
- monitoring: мониторинг изменений/рисков
- generic: универсальное расследование связей

Question: {question}
"""
            text = self.llm.complete(prompt, max_tokens=200).strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:].strip()
            data = json.loads(text)
            sc = data.get("scenario", "generic")
            if sc not in SCENARIOS:
                sc = "generic"
            return {"scenario": sc, "reason": data.get("reason", "")}
        except Exception:
            return heuristic

    def _heuristic(self, question: str) -> Dict[str, str]:
        q = question.lower()
        for sc, keys in _HEURISTIC_MAP:
            if any(k in q for k in keys):
                return {"scenario": sc, "reason": f"heuristic: {sc}"}
        return {"scenario": "generic", "reason": "heuristic: default"}


def _build_context(data: Dict[str, Any]) -> Dict[str, Any]:
    """Компактный контекст проверенных данных для LLM."""
    return {
        "query": data.get("query", ""),
        "source": data.get("source"),
        "destination": data.get("destination"),
        "verdict": data.get("verdict"),
        "resonance_R": data.get("resonance_R"),
        "active_window_size": data.get("active_window_size"),
        "paths": data.get("paths", [])[:5],
        "total_share_pct": data.get("total_share_pct"),
        "causal_top_nodes": data.get("causal_top_nodes", [])[:5],
        "two_level_audit": data.get("two_level_audit"),
        "goal_gate": data.get("goal_gate"),
        "hash": data.get("hash"),
        "diff_summary": data.get("diff_summary"),
    }


def compose_scenario_answer(scenario: str, question: str, data: Dict[str, Any],
                            llm: LLMClient = None) -> str:
    """
    LLM-композитор ответа по сценарию.
    Промпт жёстко ограничивает модель: только приведённые факты.
    """
    llm = llm or LLMClient()
    ctx = _build_context(data)
    context_json = json.dumps(ctx, ensure_ascii=False, indent=1)

    scenario_instructions = {
        "aml_check": (
            "Сформируй вердикт по AML-признакам: какие цепочки нарушают правило, "
            "где офшорные узлы, насколько устойчив резонанс. Тон — экспертный, для комплаенса."
        ),
        "due_diligence": (
            "Составь краткое due diligence-резюме контрагента: связи, доли контроля, "
            "юрисдикции, регуляторы, выявленные риски и недостающие данные."
        ),
        "ownership_chain": (
            "Опиши цепочку владения от источника к цели: каждый шаг, долю, "
            "юрисдикцию, бенефициарный контроль. Укажи суммарную долю."
        ),
        "compare_entities": (
            "Сравни две сущности: связи, доли, юрисдикции, роли. Выдели ключевые различия."
        ),
        "compliance_report": (
            "Составь структурированный отчёт для регулятора: метаданные, вердикт, "
            "доказательства (физические и логические), рекомендации."
        ),
        "monitoring": (
            "Сформулируй мониторинговый отчёт: текущее состояние, чувствительность "
            "резонанса, что стоит отслеживать."
        ),
        "generic": (
            "Дай развёрнутый ответ по результатам расследования, опираясь строго на данные."
        ),
    }
    instruction = scenario_instructions.get(scenario, scenario_instructions["generic"])

    prompt = f"""
Ты — аналитик платформы Advisor (OSRA). Отвечай на русском языке.
Используй ТОЛЬКО факты из приведённого контекста. НЕ выдумывай новые факты,
числа или связи. Если данных недостаточно — прямо скажи об этом.

Сценарий: {scenario}
Инструкция: {instruction}

Вопрос: {question}

Проверенный контекст (JSON):
{context_json}

Ответ:
"""
    if not llm.available:
        # fallback: простая детерминированная сводка
        return _fallback_answer(scenario, ctx)
    return llm.complete(prompt, max_tokens=1200) or _fallback_answer(scenario, ctx)


def _fallback_answer(scenario: str, ctx: Dict[str, Any]) -> str:
    lines = [f"## {scenario.replace('_', ' ').upper()}"]
    lines.append(f"**Вопрос:** {ctx.get('query', '')}")
    lines.append(f"**Расследование:** `{ctx.get('source')}` → `{ctx.get('destination')}`")
    lines.append(f"**Вердикт:** {ctx.get('verdict')}")
    if ctx.get("resonance_R") is not None:
        lines.append(f"**Резонанс R:** {ctx['resonance_R']}")
    if ctx.get("total_share_pct") is not None:
        lines.append(f"**Суммарная доля:** {ctx['total_share_pct']}%")
    for p in ctx.get("paths", []):
        lines.append(f"- `{' → '.join(p['path'])}` (вес {p['weight']})")
    lines.append(f"**Двухуровневый аудит:** {ctx.get('two_level_audit', {}).get('verdict')}")
    lines.append(f"**Хэш:** `{ctx.get('hash')}`")
    return "\n".join(lines)
