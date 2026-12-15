"""
Causal Tracer (L1-аудит): «почему возник резонанс».

Механизмы:
1. Ablation Attribution: для каждого узла доказательного пути удаляем его из
   графа и пересчитываем резонанс R(src,dst) + наличие пути.
   φ_i = R_baseline − R(без узла i). Чем больше φ_i, тем критичнее узел.
   Это напрямую связано с путями доказательства — аудит корректен по построению.
2. Noise-Probe Stability: S = R(clean) − mean(R(noisy)) — устойчивость.
"""
import math
import random
from collections import deque
from typing import Dict, List, Any

from core.s0_continuum import KuramotoContinuumEngine
from core.reasoner import _phase_distance


def _has_path(edges: List[list], src: str, dst: str, max_hops: int = 8) -> bool:
    """BFS-проверка существования пути в неориентированном графе."""
    if src == dst:
        return True
    adj = {}
    for e in edges:
        if len(e) < 2:
            continue
        a, b = e[0], e[1]
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    q = deque([(src, 0)])
    seen = {src}
    while q:
        cur, depth = q.popleft()
        if depth >= max_hops:
            continue
        for nb in adj.get(cur, []):
            if nb == dst:
                return True
            if nb not in seen:
                seen.add(nb)
                q.append((nb, depth + 1))
    return False


def _pair_resonance(theta: Dict[str, float], a: str, b: str) -> float:
    if a not in theta or b not in theta:
        return 0.0
    pa, pb = theta[a], theta[b]
    re_part = (math.cos(pa) + math.cos(pb)) / 2.0
    im_part = (math.sin(pa) + math.sin(pb)) / 2.0
    return math.sqrt(re_part * re_part + im_part * im_part)


class CausalTracer:
    """
    Каузальный след фазового поля относительно пары (src, dst).
    """

    def __init__(self, nodes: List[str], edges: List[list], seed: int = 7):
        self.nodes = list(nodes)
        self.edges = [list(e) for e in edges]
        self.seed = seed

    def _field(self, nodes=None, edges=None) -> KuramotoContinuumEngine:
        cont = KuramotoContinuumEngine(
            nodes if nodes is not None else self.nodes,
            edges if edges is not None else self.edges,
        )
        for _ in range(8):
            cont.step_rk4()
        return cont

    def baseline_state(self, src: str, dst: str) -> Dict[str, Any]:
        cont = self._field()
        R0 = _pair_resonance(cont.theta, src, dst)
        return {"R0": R0, "theta": cont.theta, "field": cont}

    def ablation_attribution(self, src: str, dst: str,
                             proof_nodes: List[str] = None,
                             max_ablate: int = 15) -> Dict[str, Any]:
        """
        Для каждого узла из proof_nodes удаляем его из графа:
        - пересчитываем резонанс R_abl;
        - пересчитываем наличие пути (есть ли путь src->dst вообще).
        φ_i = R0 − R_abl. Если путь исчезает — помечаем is_critical=True.
        """
        baseline = self.baseline_state(src, dst)
        R0 = baseline["R0"]

        # базовое наличие пути (до абляции) — BFS
        base_has_path = _has_path(self.edges, src, dst)

        candidates = list(dict.fromkeys(proof_nodes or []))[:max_ablate]
        contrib = {}
        for n in candidates:
            if n == src or n == dst:
                contrib[n] = {"phi": 0.0, "is_critical": False, "path_removed": False, "weight_drop": 0.0}
                continue
            nodes_abl = [x for x in self.nodes if x != n]
            edges_abl = [e for e in self.edges if e[0] != n and e[1] != n]
            # резонанс без узла
            try:
                field_abl = self._field(nodes_abl, edges_abl)
                R_abl = _pair_resonance(field_abl.theta, src, dst)
            except Exception:
                R_abl = 0.0
            # путь без узла — дешёвый BFS
            path_removed = base_has_path and not _has_path(edges_abl, src, dst)

            phi = max(0.0, R0 - R_abl)
            is_critical = bool(path_removed)
            contrib[n] = {
                "phi": round(phi, 6),
                "is_critical": is_critical,
                "path_removed": path_removed,
                "weight_drop": 0.0,
            }

        ranked = sorted(contrib.items(), key=lambda x: (-x[1]["phi"], not x[1]["is_critical"]))
        return {
            "R0": round(R0, 6),
            "contributions": contrib,
            "top_causal_nodes": [
                {"node": n, "phi": v["phi"], "is_critical": v["is_critical"]}
                for n, v in ranked[:15]
            ],
            "total_attributed": round(sum(v["phi"] for v in contrib.values()), 6),
        }

    def noise_probe_stability(self, src: str, dst: str,
                              noise_level: float = 0.05,
                              trials: int = 5) -> Dict[str, Any]:
        """
        S = R_clean − mean(R_noisy). S < 0.1 → резонанс устойчив.
        """
        baseline = self.baseline_state(src, dst)
        R0 = baseline["R0"]
        base_theta = baseline["theta"]

        rng = random.Random(self.seed)
        noisy_R = []
        for _ in range(trials):
            theta_noisy = dict(base_theta)
            for n in theta_noisy:
                theta_noisy[n] = (theta_noisy[n] + rng.uniform(-noise_level, noise_level)) % (2 * math.pi)
            noisy_R.append(_pair_resonance(theta_noisy, src, dst))

        mean_noisy = sum(noisy_R) / len(noisy_R)
        S = R0 - mean_noisy
        return {
            "R_clean": round(R0, 6),
            "R_noisy_mean": round(mean_noisy, 6),
            "R_noisy_std": round((sum((x - mean_noisy) ** 2 for x in noisy_R) / len(noisy_R)) ** 0.5, 6),
            "stability_S": round(S, 6),
            "is_robust": S < 0.10,
        }

    def run(self, src: str, dst: str, active_window: List[str] = None,
            proof_nodes: List[str] = None) -> Dict[str, Any]:
        """Полный каузальный след: ablation + noise-probe."""
        abst = self.ablation_attribution(src, dst, proof_nodes=proof_nodes)
        noise = self.noise_probe_stability(src, dst)
        return {
            "perturbation": abst,
            "noise_probe": noise,
            "summary": {
                "resonance_R0": abst["R0"],
                "top_causal_nodes": [x["node"] for x in abst["top_causal_nodes"][:5]],
                "robustness": "robust" if noise["is_robust"] else "fragile",
            },
        }
