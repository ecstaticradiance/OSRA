import math
import hashlib
import re
import os
from typing import List, Dict, Any, Tuple

_EMBED_MODEL = os.environ.get("OSRA_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
_EMBED_CACHE = {}


def _get_embedder():
    if "embedder" not in _EMBED_CACHE:
        from fastembed import TextEmbedding
        _EMBED_CACHE["embedder"] = TextEmbedding(model_name=_EMBED_MODEL)
    return _EMBED_CACHE["embedder"]


def _embed_text(text: str) -> List[float]:
    try:
        emb = _get_embedder().embed([text])
        return list(next(iter(emb)))
    except Exception:
        return []

class S3GoalHyperphasor:
    """
    Layer S3: Goal Hyperphasor & Intent Engine.
    Encodes goals and operational plans in Lobachevsky hyperbolic space 
    and executes Goal Gate resonance verification checks.
    """
    def __init__(self, dimension: int = 8):
        self.dimension = dimension

    def encode_from_text(self, text: str) -> List[float]:
        """
        Кодирование текста в вектор: сначала настоящие эмбеддинги
        (fastembed ONNX), если они доступны; иначе детерминированный
        md5-фолбэк (чтобы система работала и без загрузки модели).
        """
        embed = _embed_text(str(text))
        if embed:
            # режем/дополняем до dimension
            if len(embed) >= self.dimension:
                return embed[:self.dimension]
            return embed + [0.0] * (self.dimension - len(embed))

        # fallback: md5-слова
        words = re.findall(r"[a-zа-я0-9]+", str(text).lower())
        vec = []
        for i in range(self.dimension):
            w = words[i] if i < len(words) else ""
            h = int(hashlib.md5(w.encode("utf-8")).hexdigest(), 16) if w else 0
            val = (h % 2000000000) / 1000000000.0 - 1.0
            vec.append(round(val, 6))
        return vec

    def encode_hyperbolic_space(self, vector: List[float]) -> Tuple[List[float], List[float]]:
        """Maps vector into hyperbolic amplitudes (atanh scaling) and deterministic phases."""
        max_abs = max(1e-5, max(abs(x) for x in vector))
        amplitudes = []
        phases = []
        for d, val in enumerate(vector[:self.dimension]):
            normalized = max(-0.99, min(0.99, val / max_abs))
            u_d = math.atanh(abs(normalized))
            theta_d = -math.pi + (2.0 * math.pi * d) / self.dimension
            amplitudes.append(u_d)
            phases.append(theta_d)
        return amplitudes, phases

    def goal_gate_resonance_check(self, plan_vector: List[float], goal_vector: List[float], threshold: float = 0.35) -> Dict[str, Any]:
        """
        Резонанс план-цель: косинусная близость векторов.
        Если векторы пришли из настоящих эмбеддингов — это осмысленная мера;
        для fallback-md5 тоже работает (но менее семантично).
        """
        p = list(plan_vector)[:self.dimension]
        g = list(goal_vector)[:self.dimension]
        if not p or not g:
            return {"resonance_score": 0.0, "threshold": threshold, "approved": False,
                    "status": "GOAL_GATE_INHIBITED_MISALIGNMENT"}

        dot = sum(a * b for a, b in zip(p, g))
        norm_p = math.sqrt(sum(a * a for a in p)) + 1e-12
        norm_g = math.sqrt(sum(b * b for b in g)) + 1e-12
        resonance = dot / (norm_p * norm_g)

        approved = bool(resonance >= threshold)
        return {
            "resonance_score": round(float(resonance), 4),
            "threshold": float(threshold),
            "approved": approved,
            "status": "GOAL_GATE_APPROVED" if approved else "GOAL_GATE_INHIBITED_MISALIGNMENT"
        }
