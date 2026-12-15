import math
from typing import List

from core.s0_continuum import KuramotoContinuumEngine
from core.semantics import interpret_predicate, is_ownership_predicate, entity_offshore_status


def _phase_distance(a: float, b: float) -> float:
    """Кратчайшая дуга между фазами (0..π)."""
    d = abs(a - b) % (2.0 * math.pi)
    return min(d, 2.0 * math.pi - d)


class SemanticReasoner:
    """
    Верхний семантический резонер: детерминированное построение логического дерева
    вывода ответа (Auditable Decision Trace) и проверка комплаенса (Policy-as-Code).
    """
    def __init__(self, nodes, edges, offshore_set):
        self.nodes = nodes
        self.edges = edges
        self.offshore = offshore_set

    def add_edge(self, s, o, w, p):
        if s not in self.nodes: self.nodes.append(s)
        if o not in self.nodes: self.nodes.append(o)
        self.edges.append((s, o, w, p))

    def _neighbors(self, node: str) -> List[str]:
        """Соседи узла по рёбрам в ОБЕ стороны (неориентированный граф)."""
        out = []
        for a, b, _, _ in self.edges:
            if a == node:
                out.append(b)
            elif b == node:
                out.append(a)
        return out

    def select_active_window(self, theta, src, dst, max_depth=6):
        """
        Сужение поиска (S0): BFS-достижимость от src с глубиной max_depth
        по неориентированным рёбрам.

        Kuramoto при этом НЕ отсекает узлы (иначе на реальных графах теряются
        пути), а используется для ПРИОРИТИЗАЦИИ обхода соседей (см. find_paths)
        и как метрика когерентности (R) в дереве вывода.

        Для малых графов (<= 20 узлов) окно = весь граф.
        """
        if theta is None or src not in theta:
            return set(self.nodes)

        if len(self.nodes) <= 20:
            return set(self.nodes)

        active = {src}
        frontier = [src]
        seen = {src}
        depth = 0
        while frontier and depth < max_depth:
            nxt = []
            for cur in frontier:
                for nb in self._neighbors(cur):
                    if nb not in seen:
                        seen.add(nb)
                        active.add(nb)
                        nxt.append(nb)
            frontier = nxt
            depth += 1
        return active

    def find_paths(self, src, dst, max_depth=5, max_paths=200, theta=None, active_window=None):
        """
        Поиск путей DFS.

        Если переданы фазы Kuramoto (theta):
          - поиск идёт только по узлам активного окна (сужение, физика влияет);
          - соседи обходятся в порядке фазовой близости к текущему узлу.
        Возвращает [(path, weight, [predicates]), ...]
        """
        if active_window is None:
            active_window = self.select_active_window(theta, src, dst) if theta else set(self.nodes)

        paths = []
        def dfs(cur, path, weight, preds):
            if len(paths) >= max_paths:
                return
            if len(path) > max_depth + 1: return
            if cur == dst and len(path) > 1:
                paths.append((list(path), weight, list(preds)))
                return
            # неориентированный обход: ребро (a,b) даёт переход a->b и b->a
            neighbors = []
            for a, b, w, p in self.edges:
                if a == cur and b not in path and b in active_window:
                    neighbors.append((b, w, p))
                elif b == cur and a not in path and a in active_window:
                    neighbors.append((a, w, p))
            if theta is not None and cur in theta:
                neighbors.sort(key=lambda e: abs(theta.get(e[0], 0) - theta[cur]))
            for nxt, w, p in neighbors:
                dfs(nxt, path + [nxt], weight * w, preds + [p])
        dfs(src, [src], 1.0, [])
        return sorted(paths, key=lambda x: -x[1])

    def evaluate_rule(self, path, weight, predicates):
        """
        Policy-as-Code с учётом семантики:
        нарушение AML-409 = на пути ЕСТЬ предикат владения/контроля
                              И совокупный вес > 0.25
                              И хотя бы один узел пути — офшорный
                              (сам узел или через ребро registeredIn/incorporatedIn).
        """
        offshore_hits = sum(1 for n in path if entity_offshore_status(n, self.edges, self.offshore))
        has_ownership = any(is_ownership_predicate(p) for p in predicates)
        is_violation = (has_ownership and weight > 0.25 and offshore_hits > 0)
        rule_id = "AML-409 (Offshore Proxy Control)" if is_violation else "KYC-PASS (Standard Link)"
        verdict = "VIOLATION" if is_violation else "OK"
        return rule_id, verdict

    def build_decision_tree(self, src, dst, theta=None, filters=None):
        """
        Строит детерминированное дерево вывода.

        :param theta: готовые фазы Kuramoto (если None — считаются внутри через RK4).
        :param filters: dict с порогами: {"coherence_threshold": float | None}
        """
        if theta is None:
            continuum = KuramotoContinuumEngine(self.nodes, self.edges)
            for _ in range(6):
                continuum.step_rk4()
            theta = continuum.theta

        filters = filters or {}

        # S0: осцилляторное окно (сужение поиска) + направленный обход
        active_window = self.select_active_window(theta, src, dst)
        paths = self.find_paths(src, dst, theta=theta, active_window=active_window)
        if not paths:
            paths = self.find_paths(src, dst, theta=theta, active_window=set(self.nodes))

        # степени узлов (для вердикта INSUFFICIENT_DATA)
        degrees = {n: 0 for n in self.nodes}
        for a, b, _, _ in self.edges:
            if a in degrees: degrees[a] += 1
            if b in degrees: degrees[b] += 1

        src_phase = theta.get(src)
        dst_phase = theta.get(dst)
        resonance_score = None
        if src_phase is not None and dst_phase is not None:
            re_part = (math.cos(src_phase) + math.cos(dst_phase)) / 2.0
            im_part = (math.sin(src_phase) + math.sin(dst_phase)) / 2.0
            resonance_score = round(math.sqrt(re_part * re_part + im_part * im_part), 4)

        # Otsu-фильтр: считаем распределение когерентности путей и отсекаем
        # аномально рассинхронизированные (если фильтр включён).
        coherence_threshold = filters.get("coherence_threshold") if isinstance(filters, dict) else None
        if coherence_threshold is None and paths:
            diffs_all = []
            for path, _, _ in paths:
                local = [
                    _phase_distance(theta.get(path[i], 0.0), theta.get(path[i + 1], 0.0))
                    for i in range(len(path) - 1)
                    if path[i] in theta and path[i + 1] in theta
                ]
                if local:
                    diffs_all.append(sum(local) / len(local))
            if diffs_all:
                from core.phase_locking import otsu_threshold as _otsu
                coherence_threshold = _otsu(diffs_all)
                # если Otsu не разделяет (порог >= максимума) — берём медиану
                if coherence_threshold >= max(diffs_all):
                    diffs_all.sort()
                    coherence_threshold = diffs_all[len(diffs_all) // 2]

        if coherence_threshold is not None:
            kept = []
            for path, weight, predicates in paths:
                local = [
                    _phase_distance(theta.get(path[i], 0.0), theta.get(path[i + 1], 0.0))
                    for i in range(len(path) - 1)
                    if path[i] in theta and path[i + 1] in theta
                ]
                avg = (sum(local) / len(local)) if local else 0.0
                if avg <= coherence_threshold:
                    kept.append((path, weight, predicates))
            paths = kept

        tree = {
            "source": src,
            "destination": dst,
            "total_paths": len(paths),
            "kuramoto_resonance": resonance_score,
            "oscilatory_active_window_size": len(active_window),
            "active_window": sorted(active_window),
            "coherence_otsu_threshold": round(coherence_threshold, 4) if coherence_threshold is not None else None,
            "inference_steps": []
        }

        for path, weight, predicates in paths:
            order_param = KuramotoContinuumEngine.order_parameter(theta, self.nodes, path)
            # локальная когерентность пути: средний Δθ между соседями
            local_diffs = [
                _phase_distance(theta.get(path[i], 0.0), theta.get(path[i + 1], 0.0))
                for i in range(len(path) - 1)
                if path[i] in theta and path[i + 1] in theta
            ]
            coherence_avg = round(sum(local_diffs) / len(local_diffs), 4) if local_diffs else None

            # Полярность пути: знак суммарного фазового сдвига от src к dst
            net_phase = 0.0
            for i in range(len(path) - 1):
                if path[i] in theta and path[i + 1] in theta:
                    diff = (theta[path[i + 1]] - theta[path[i]]) % (2 * math.pi)
                    net_phase += diff if diff < math.pi else diff - 2 * math.pi
            polarity = "+" if net_phase >= 0 else "-"

            rule_id, verdict = self.evaluate_rule(path, weight, predicates)

            premises = []
            semantics = []
            for i in range(len(path) - 1):
                s, o = path[i], path[i + 1]
                p = predicates[i]
                edge_w = next((e[2] for e in self.edges if e[0] == s and e[1] == o), 1.0)
                premises.append(f"Fact: Edge('{s}', '{o}', weight={edge_w})")
                semantics.append({
                    "subject": s,
                    "predicate": p,
                    "object": o,
                    "meaning": interpret_predicate(p),
                })

            # evidence: почему этот шаг важен (аудируемое объяснение)
            evidence = [
                f"Осцилляторная когерентность пути R={order_param:.4f} (порог резонанса 0.8)",
                f"Суммарный вес пути {weight:.4f}",
                f"Активное окно S0: {len(active_window)} узлов (сужение поиска по фазам)",
            ]
            for sem in semantics:
                evidence.append(
                    f"Семантика: «{sem['subject']} — {sem['predicate']} — {sem['object']}» ⇒ {sem['meaning']}"
                )

            tree["inference_steps"].append({
                "path": path,
                "predicates": predicates,
                "cumulative_weight": round(weight, 4),
                "phase_order_param": round(order_param, 4),
                "coherence_avg": coherence_avg,
                # Enriched Triplet-поля
                "strength": round(order_param, 4),
                "polarity": polarity,
                "cluster_id": 0,  # 0 = вне кластеризации (расширяется позже)
                "applied_rule": rule_id,
                "verdict": verdict,
                "premises": premises,
                "semantic_interpretation": semantics,
                "evidence": evidence,
            })

        has_violation = any(s["verdict"] == "VIOLATION" for s in tree["inference_steps"])
        if has_violation:
            tree["final_verdict"] = "VIOLATION"
        elif paths:
            tree["final_verdict"] = "OK"
        else:
            # Различаем «связи нет» и «слишком мало данных для вывода».
            min_degree = min(degrees.get(src, 0), degrees.get(dst, 0))
            if min_degree < 2:
                tree["final_verdict"] = "INSUFFICIENT_DATA"
            else:
                tree["final_verdict"] = "NO_PATH"
        tree["degree_source"] = degrees.get(src, 0)
        tree["degree_destination"] = degrees.get(dst, 0)

        return tree, theta
