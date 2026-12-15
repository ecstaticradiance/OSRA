"""
Symbolic Grounding Bridge (физика → семантика).

1. N:M Phase-Locking: |n·θ_i − m·θ_j| < ε → «фазовая связь» между узлами.
2. Otsu-порог: адаптивное разделение сигнала/шума по распределению Δθ
   (порог берётся из гистограммы, а не назначается вручную).
3. Кандидаты-гипотезы: пары без прямого ребра, прошедшие резонанс
   и N:M-тест.
"""
import math
from typing import Dict, List, Any, Tuple

from core.reasoner import _phase_distance


def otsu_threshold(values: List[float], bins: int = 50) -> float:
    """
    Классический метод Оцу для поиска порога, разделяющего
    два класса (сигнал/шум) в одномерном распределении.
    """
    if not values:
        return 0.0
    lo, hi = min(values), max(values)
    if hi - lo < 1e-12:
        return lo

    hist, edges = _histogram(values, bins, lo, hi)
    total = sum(hist)
    if total == 0:
        return (lo + hi) / 2

    # веса и средние классов
    sum_all = sum(w * (edges[i] + edges[i + 1]) / 2 for i, w in enumerate(hist))
    w_b = 0.0
    sum_b = 0.0
    best_threshold = lo
    best_variance = -1.0

    for i, w in enumerate(hist):
        w_b += w
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += w * (edges[i] + edges[i + 1]) / 2
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        between = w_b * w_f * (m_b - m_f) ** 2
        if between > best_variance:
            best_variance = between
            best_threshold = edges[i + 1]

    return best_threshold


def _histogram(values: List[float], bins: int, lo: float, hi: float) -> Tuple[List[int], List[float]]:
    hist = [0] * bins
    width = (hi - lo) / bins if bins > 1 else 1.0
    edges = [lo + i * width for i in range(bins + 1)]
    for v in values:
        idx = min(bins - 1, max(0, int((v - lo) / width))) if width > 0 else 0
        hist[idx] += 1
    return hist, edges


def find_nm_locks(theta: Dict[str, float], nodes: List[str],
                  n_max: int = 3, epsilon: float = 0.15,
                  existing_edges: List[list] = None) -> List[Dict[str, Any]]:
    """
    N:M Phase-Locking: для каждой пары узлов ищем соотношение n:m,
    при котором |nθ_i − mθ_j| < ε (по модулю 2π).
    Возвращает только пары БЕЗ прямого ребра (кандидаты).
    """
    existing = set()
    for e in (existing_edges or []):
        existing.add((e[0], e[1]))
        existing.add((e[1], e[0]))

    locks = []
    active = [n for n in nodes if n in theta]
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a, b = active[i], active[j]
            if (a, b) in existing:
                continue
            for n in range(1, n_max + 1):
                for m in range(1, n_max + 1):
                    diff = abs(n * theta[a] - m * theta[b]) % (2 * math.pi)
                    diff = min(diff, 2 * math.pi - diff)
                    if diff < epsilon:
                        strength = 1.0 - diff / epsilon
                        locks.append({
                            "subject": a,
                            "object": b,
                            "n": n,
                            "m": m,
                            "strength": round(strength, 4),
                            "phase_diff": round(diff, 6),
                        })
                        break
                else:
                    continue
                break
    # дедупликация по паре (берём лучший n:m)
    best_by_pair: Dict[Tuple[str, str], Dict] = {}
    for lock in locks:
        key = (lock["subject"], lock["object"])
        if key not in best_by_pair or lock["strength"] > best_by_pair[key]["strength"]:
            best_by_pair[key] = lock
    return list(best_by_pair.values())


def resonance_candidates(theta: Dict[str, float], nodes: List[str],
                        edges: List[list],
                        min_R: float = 0.80,
                        max_candidates: int = 40) -> List[Dict[str, Any]]:
    """
    Пары без прямого ребра с когерентностью R >= min_R.
    Дополнительно вычисляет фазовую разность Δθ и полярность (знак).
    """
    existing = set()
    for e in edges:
        existing.add((e[0], e[1]))
        existing.add((e[1], e[0]))

    candidates = []
    active = [n for n in nodes if n in theta]
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a, b = active[i], active[j]
            if (a, b) in existing:
                continue
            pa, pb = theta[a], theta[b]
            re_part = (math.cos(pa) + math.cos(pb)) / 2.0
            im_part = (math.sin(pa) + math.sin(pb)) / 2.0
            R = math.sqrt(re_part * re_part + im_part * im_part)
            if R >= min_R:
                dtheta = _phase_distance(pa, pb)
                polarity = "+" if (pb - pa) % (2 * math.pi) < math.pi else "-"
                candidates.append({
                    "subject": a,
                    "object": b,
                    "R": round(R, 4),
                    "delta_theta": round(dtheta, 4),
                    "polarity": polarity,
                })
            if len(candidates) >= max_candidates * 3:
                break
        if len(candidates) >= max_candidates * 3:
            break

    candidates.sort(key=lambda x: -x["R"])
    return candidates[:max_candidates]
