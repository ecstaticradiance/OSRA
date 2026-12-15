import re
from typing import List, Dict, Any, Tuple

from core.entity_classifier import classify_entity

# Суффиксы/префиксы корпоративных форм — не несут семантики
_CORP_STOPWORDS = {
    "ltd", "limited", "inc", "llc", "plc", "corp", "corporation", "corp.",
    "gmbh", "ag", "sa", "n.v.", "nv", "b.v.", "bv", "sarl", "s.a.",
    "the", "co", "company", "group", "holdings", "holding", "l.p.", "llp",
    "pvt", "pty", "ltd.", "inc.", "llc.",
}

_ADDRESS_KEYWORDS = ("street", "st", "avenue", "ave", "road", "rd", "lane",
                     "boulevard", "blvd", "square", "court", "drive", "dr",
                     "building", "house", "shelton", "king", "queen", "gardens")


def _clean_tokens(name: str) -> List[str]:
    """Чистит имя, токенизирует, удаляет корпоративные слова, пунктуацию."""
    n = str(name).strip().lower()
    n = re.sub(r"[^\w\s]", " ", n)
    tokens = n.split()
    tokens = [t for t in tokens if t and t not in _CORP_STOPWORDS]
    return tokens


# Канонические суффиксы для компаний: при слиянии «Shell plc» и «Shell» считать одним
_LEGAL_FORMS = {
    "inc", "corp", "corporation", "llc", "plc", "ltd", "limited",
    "gmbh", "ag", "sa", "sarl", "bv", "nv", "oy", "as", "s.a.",
    "n.v.", "b.v.", "l.p.", "llp", "pvt", "pty", "holdings", "holding",
    "group", "company", "co", "the",
}


def normalize_company_key(name: str) -> str:
    """
    Канонический ключ для КОМПАНИЙ: убирает юр-формы и «групповые» слова.
    («Shell plc» -> «shell», «Royal Dutch Shell» -> «royal dutch shell»)
    """
    tokens = _clean_tokens(name)
    tokens = [t for t in tokens if t not in _LEGAL_FORMS]
    return " ".join(tokens)


class MathEngine:
    """
    B2: Математический прозвон.
    Детерминированные вычисления поверх графа: доли контроля, транзитивные
    произведения весов, суммы по всем путям.
    """

    def __init__(self, nodes: List[str], edges: List[list]):
        self.nodes = nodes
        self.edges = edges  # [subject, object, weight, predicate]

    def find_paths(self, src: str, dst: str, max_depth: int = 5, max_paths: int = 100) -> List[Tuple[List[str], float, List[str]]]:
        """Все пути src->dst с произведением весов, ограниченные по количеству."""
        results = []
        adj = {}
        for s, o, w, p in self.edges:
            adj.setdefault(s, []).append((o, float(w), p))
            adj.setdefault(o, []).append((s, float(w), p))  # неориентированный доступ
        visited = {src}

        def dfs(cur: str, path: List[str], weight: float, predicates: List[str], depth: int):
            if len(results) >= max_paths:
                return
            if cur == dst and depth > 0:
                results.append((list(path), weight, list(predicates)))
                return
            if depth >= max_depth:
                return
            for nxt, w, p in adj.get(cur, []):
                if nxt in visited:
                    continue
                visited.add(nxt)
                path.append(nxt)
                predicates.append(p)
                dfs(nxt, path, weight * w, predicates, depth + 1)
                visited.discard(nxt)
                path.pop()
                predicates.pop()

        dfs(src, [src], 1.0, [], 0)
        results.sort(key=lambda x: -x[1])
        return results

    def compute_share(self, src: str, dst: str) -> Dict[str, Any]:
        """
        Итоговая доля контроля src над dst = сумма произведений весов по всем путям.
        Возвращает трассировку формул.
        """
        paths = self.find_paths(src, dst)
        total = 0.0
        details = []
        for path, weight, preds in paths:
            total += weight
            formula = " × ".join(f"{w:.2f}" if w < 1 else f"{w:.0f}"
                                  for w in _path_weights(self.edges, path))
            details.append({
                "path": path,
                "weights": _path_weights(self.edges, path),
                "product": round(weight, 6),
                "predicates": preds,
                "formula": formula,
            })
        return {
            "source": src,
            "destination": dst,
            "paths_found": len(paths),
            "total_share": round(total, 6),
            "details": details,
        }


def _path_weights(edges: List[list], path: List[str]) -> List[float]:
    """Вытаскивает веса рёбер вдоль пути."""
    edge_map = {}
    for s, o, w, p in edges:
        edge_map[(s, o)] = float(w)
        edge_map[(o, s)] = float(w)
    weights = []
    for i in range(len(path) - 1):
        weights.append(edge_map.get((path[i], path[i+1]), 1.0))
    return weights


class SemanticProbe:
    """
    B3: Семантический прозвон.
    Кросс-проверка фактов, дедупликация сущностей, резолюция конфликтов.
    """

    def __init__(self):
        pass

    @staticmethod
    def normalize_entity(name: str) -> str:
        """Канонизация имени сущности: без пунктуации и корпоративных суффиксов."""
        tokens = _clean_tokens(name)
        return " ".join(tokens)

    @staticmethod
    def is_address_like(name: str) -> bool:
        """Похоже ли имя узла на адрес (содержит адресные/гео-маркеры)."""
        n = str(name).lower()
        if any(k in n for k in _ADDRESS_KEYWORDS):
            return True
        # начинается с цифры или содержит почтовый индекс
        if re.match(r"^\d", n.strip()):
            return True
        return False

    @staticmethod
    def merge_duplicate_nodes(nodes: List[str], edges: List[list]):
        """
        Слияние узлов-дубликатов по каноническому имени.
        Рёбра перенаправляются на канонический узел; петли отбрасываются;
        рёбра дедуплицируются (максимальный вес).

        Для компаний используется дополнительная канонизация (юр-формы).
        Возвращает (new_nodes, new_edges, stats, groups).
        """
        groups: Dict[str, List[str]] = {}
        for n in nodes:
            key = SemanticProbe.normalize_entity(n)
            if not key:
                continue
            groups.setdefault(key, []).append(n)

        # Слияние компаний по каноническому ключу (юр-формы игнорируются).
        # «Shell PLC» -> ключ "shell"; «Royal Dutch Shell plc» -> "royal dutch shell".
        # Затем объединяем группы, у которых есть ОБЩИЙ ключ компании.
        company_groups: Dict[str, List[str]] = {}
        for key, members in list(groups.items()):
            if classify_entity(members[0]) == "company":
                ckey = normalize_company_key(members[0])
                if ckey:
                    company_groups.setdefault(ckey, []).extend(members)

        # групп-слияние: «Shell» и «Shell PLC» -> один узел
        merged_groups: Dict[str, List[str]] = {}
        for ckey, members in company_groups.items():
            # если уже есть группа с таким именем — расширяем
            added_to_existing = False
            for existing_key, existing_members in merged_groups.items():
                if existing_key in ckey or ckey in existing_key:
                    merged_groups[existing_key] = list(set(existing_members) | set(members))
                    added_to_existing = True
                    break
            if not added_to_existing:
                merged_groups[ckey] = list(set(members))

        # применяем слияние: все члены группы указывают на один канонический узел
        for ckey, members in merged_groups.items():
            if len(members) > 1:
                for m in members:
                    key = SemanticProbe.normalize_entity(m)
                    groups[key] = members

        canonical: Dict[str, str] = {}
        for key, members in groups.items():
            # канонический узел — самый «полный» (максимальная длина имени)
            canonical[key] = max(members, key=len)

        new_nodes = [canonical[k] for k in groups if canonical[k]]
        new_edges = []
        stats = {"nodes_merged": len(nodes) - len(new_nodes), "edges_redirected": 0}

        for s, o, w, p in edges:
            ns = canonical.get(SemanticProbe.normalize_entity(s), s)
            no = canonical.get(SemanticProbe.normalize_entity(o), o)
            if ns == no:
                continue  # петля после слияния
            if ns != s or no != o:
                stats["edges_redirected"] += 1
            # гарантируем, что концы рёбер есть среди узлов
            if ns not in new_nodes:
                new_nodes.append(ns)
            if no not in new_nodes:
                new_nodes.append(no)
            new_edges.append([ns, no, float(w), p])

        dedup, dedup_stats = SemanticProbe.deduplicate_edges(new_edges)
        stats.update(dedup_stats)
        return new_nodes, dedup, stats, groups

    @staticmethod
    def deduplicate_edges(edges: List[list]) -> Tuple[List[list], Dict[str, int]]:
        """
        Дедупликация рёбер: одна пара + один предикат -> максимальный вес.
        Возвращает (новые рёбра, статистика).
        """
        best = {}
        stats = {"identical_merged": 0, "conflicts_resolved": 0}
        for s, o, w, p in edges:
            key = (SemanticProbe.normalize_entity(s), SemanticProbe.normalize_entity(o), str(p).strip().lower())
            if key not in best:
                best[key] = [s, o, float(w), p]
            else:
                old_w = best[key][2]
                if abs(old_w - float(w)) < 1e-9:
                    stats["identical_merged"] += 1
                else:
                    stats["conflicts_resolved"] += 1
                    # резолюция: берём больший вес (более надёжный источник)
                    if float(w) > old_w:
                        best[key] = [s, o, float(w), p]
        return list(best.values()), stats

    @staticmethod
    def find_contradictions(edges: List[list]) -> List[Dict[str, Any]]:
        """Ищет пары узлов с противоречивыми предикатами."""
        from collections import defaultdict
        groups = defaultdict(list)
        for s, o, w, p in edges:
            key = (SemanticProbe.normalize_entity(s), SemanticProbe.normalize_entity(o))
            groups[key].append((p, float(w)))
        contradictions = []
        for key, preds in groups.items():
            distinct_preds = set(p for p, _ in preds)
            if len(distinct_preds) > 1:
                contradictions.append({
                    "source": key[0],
                    "destination": key[1],
                    "predicates": sorted(distinct_preds),
                    "weights": [w for _, w in preds],
                })
        return contradictions
