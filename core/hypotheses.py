import json
import math
from collections import Counter
from typing import List, Dict, Any, Tuple

from core.s0_continuum import KuramotoContinuumEngine
from core.llm import LLMClient

RESONANCE_THRESHOLD = 0.80
HYPOTHESIS_WEIGHT = 0.45
MIN_PHASE_DIFF = 0.08  # слишком малая разница фаз = неразличимые узлы (глобальный резонанс)

# Предикаты, которые делают узел «бизнес-сущностью»
BUSINESS_PREDICATES = {
    "owns", "control", "controls", "controlledby", "holds", "holdssharesin",
    "ownsstakein", "registeredin", "incorporatedin", "registeredat",
    "locatedin", "basedin", "headquarteredin", "hasregisteredoffice",
    "usesregisteredofficeaddress", "hascorrespondenceaddress", "hasaddress",
    "certifiesaddressfor", "subsidiaryof", "parentof", "affiliatedwith",
    "colocatedwith", "partnerof", "investsin", "investedin", "acquired",
    "acquirer", "isaclientof", "providesservicesto", "isregulatedby",
    "licensedby", "authorizedby", "memberof", "directorof", "shareholderof",
    "beneficialownerof", "purchasedservice", "hasshareholder", "ownspercentof",
}

    # Служебные/шумовые узлы (UI-элементы, вики-служебные страницы)
_NOISE_KEYWORDS = (
    "table of contents", "cookie", "search", "log in", "log out", "edit",
    "help", "contents", "toggle", "mobile view", "statistics", "languages",
    "web_article", "wikipedia", "download", "print", "cite", "external",
    "navigation", "main menu", "add topic", "about", "contact", "contribute",
    "current events", "random article", "what links here", "special pages",
    "permanent link", "page information", "wikidata item", "create a book",
    "download as pdf", "tools", "actions", "read", "view source",
    "move to sidebar", "hide", "jump to content", "user", "interface",
    "document", "article", "developers", "safety contacts",
    # слова-значения и прочая не-сущность
    "yes", "no", "enabled", "disabled", "none", "true", "false",
    "n/a", "na", "null", "empty", "unknown", "неизвестно", "да", "нет",
)


def _is_noise(name: str) -> bool:
    low = str(name).lower()
    return any(k in low for k in _NOISE_KEYWORDS)


class HypothesisGenerator:
    """
    Вариант 3: Физический генератор скрытых гипотез.

    1. Релаксация Kuramoto (S0) — получаем фазы всех узлов.
    2. Попарная согласованность фаз: R_ij = |(e^{iθ_i}+e^{iθ_j})/2|.
    3. Пары без прямого ребра с высоким R -> кандидаты.
    4. Семантическая валидация через LLM (предикат или null).
    5. Добавление рёбер-гипотез с пометкой hypothesis.
    """

    def __init__(self, llm: LLMClient = None):
        self.llm = llm or LLMClient()

    # ---------- этап 1-3: физика ----------
    @staticmethod
    def _phase_coherence(theta_a: float, theta_b: float) -> float:
        re_part = (math.cos(theta_a) + math.cos(theta_b)) / 2.0
        im_part = (math.sin(theta_a) + math.sin(theta_b)) / 2.0
        return math.hypot(re_part, im_part)

    def find_candidates(self, nodes: List[str], edges: List[list],
                        max_active: int = 50, top_k: int = 20) -> List[Tuple[Tuple[str, str], float]]:
        """Возвращает [(pair, R), ...] — самые синхронные пары без прямого ребра."""
        if len(nodes) < 2:
            return []

        # 1. Определяем бизнес-узлы: те, у кого есть ребро с бизнес-предикатом
        business_nodes = set()
        for s, o, _, p in edges:
            if str(p).strip().lower() in BUSINESS_PREDICATES:
                business_nodes.add(s)
                business_nodes.add(o)

        if not business_nodes:
            return []

        continuum = KuramotoContinuumEngine(nodes, edges)
        # 2. Меньше шагов: полная синхронизация стирает различия.
        # 3 шага сохраняют различие кластеров.
        for _ in range(3):
            continuum.step_rk4()
        theta = continuum.theta

        degrees = Counter()
        for s, o, _, _ in edges:
            degrees[s] += 1
            degrees[o] += 1

        # активные = бизнес-узлы с наибольшей степенью
        active = [n for n, _ in degrees.most_common(max_active)
                  if n in business_nodes and n in theta]
        existing_pairs = set()
        for s, o, _, _ in edges:
            existing_pairs.add((s, o))
            existing_pairs.add((o, s))

        candidates = []
        for i in range(len(active)):
            for j in range(i + 1, len(active)):
                a, b = active[i], active[j]
                if (a, b) in existing_pairs:
                    continue
                if _is_noise(a) or _is_noise(b):
                    continue
                r_ab = self._phase_coherence(theta[a], theta[b])
                # отсекаем слишком синхронные (неразличимые) пары
                diff = abs(theta[a] - theta[b]) % (2 * math.pi)
                diff = min(diff, 2 * math.pi - diff)
                if diff < MIN_PHASE_DIFF:
                    continue
                if r_ab >= RESONANCE_THRESHOLD:
                    candidates.append(((a, b), r_ab))
                if len(candidates) >= 400:
                    break
            if len(candidates) >= 400:
                break

        candidates.sort(key=lambda x: -x[1])
        return candidates[:top_k]

    # ---------- этап 4: LLM-валидация ----------
    def validate_with_llm(self, candidates: List[Tuple[Tuple[str, str], float]]) -> List[Dict[str, Any]]:
        """Для каждой пары спрашивает LLM: существует ли связь и какая."""
        if not candidates:
            return []

        pairs_block = "\n".join(
            f"{i + 1}. {a} | {b}" for i, ((a, b), _) in enumerate(candidates)
        )
        prompt = f"""
You are a semantic validation engine. For each pair of entities, decide whether there is a meaningful semantic relation between them.
Output ONLY JSON: {{"pairs": [{{"index": 1, "predicate": "owns", "confidence": 0.9}}, ...]}}
- If no relation: use "predicate": null.
- Confidence 0..1, of 0.85+ to accept.
- Follow strictly the numbering of pairs.

Pairs:
{pairs_block}
"""
        try:
            text = self.llm.complete(prompt, max_tokens=1500)
            if not text:
                return []
            text = text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:].strip()
            data = json.loads(text)
            results = []
            index_map = {i: (a, b) for i, ((a, b), _) in enumerate(candidates, start=1)}
            for item in data.get("pairs", []):
                idx = item.get("index")
                pred = item.get("predicate")
                conf = float(item.get("confidence", 0))
                if idx in index_map and pred and conf >= 0.8:
                    a, b = index_map[idx]
                    results.append({
                        "subject": a, "object": b, "predicate": str(pred),
                        "confidence": conf, "R": dict(
                            ( (a, b), r) for (a, b), r in candidates
                        ).get((a, b), 0.0),
                    })
            return results
        except Exception as e:
            print(f"[Hypotheses] LLM validation failed: {str(e)[:120]}")
            return []

    # ---------- этап 5: добавление ----------
    def add_hypotheses(self, nodes: List[str], edges: List[list]) -> Dict[str, Any]:
        """Полный конвейер: физика -> кандидаты -> LLM -> рёбра."""
        candidates = self.find_candidates(nodes, edges)
        validated = self.validate_with_llm(candidates)

        added = []
        new_edges = [list(e) for e in edges]
        for v in validated:
            s, o, p = v["subject"], v["object"], v["predicate"]
            if s not in nodes:
                nodes.append(s)
            if o not in nodes:
                nodes.append(o)
            edge = [s, o, HYPOTHESIS_WEIGHT, p]
            if edge not in new_edges:
                new_edges.append(edge)
                added.append({**v, "weight": HYPOTHESIS_WEIGHT, "source": "hypothesis"})

        return {
            "status": "ok",
            "candidates_considered": len(candidates),
            "hypotheses_added": added,
            "edges_total": len(new_edges),
        }
