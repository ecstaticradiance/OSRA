"""NumpyBackend — CPU-реализация физического слоя (обёртка над KuramotoContinuumEngine)."""
import hashlib
import json
from typing import Dict, List, Any

from core.backend.base import Backend
from core.s0_continuum import KuramotoContinuumEngine


class NumpyBackend(Backend):
    name = "numpy"

    def create_field(self, nodes: List[str], edges: List[list]):
        return KuramotoContinuumEngine(nodes, edges)

    def step_field(self, field, dt: float = 0.05, K0: float = 3.0,
                   use_fixed_point: bool = True):
        field.step_rk4(dt=dt, K0=K0, use_fixed_point=use_fixed_point)

    def get_phases(self, field) -> Dict[str, float]:
        return dict(field.theta)

    def order_parameter(self, field, path: List[str]) -> float:
        return KuramotoContinuumEngine.order_parameter(field.theta, field.nodes, path)

    def ricci_flow(self, field) -> Dict[str, Any]:
        return field.offline_ricci_flow_consolidation()

    def hash_phases(self, field) -> str:
        # хеш от int64 Q32.32-фаз — битовая воспроизводимость
        q_str = json.dumps(
            {k: int(v) for k, v in sorted(field.theta_q.items())},
            sort_keys=True,
        )
        return hashlib.sha256(q_str.encode("utf-8")).hexdigest()
