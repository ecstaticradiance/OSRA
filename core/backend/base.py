"""
Backend-абстракция: единый интерфейс физического слоя.

Алгоритмы описаны один раз, исполнение подставляется:
  - NumpyBackend — CPU (отладка, детерминизм)
  - JaxBackend — GPU (заглушка на будущее)
  - LavaBackend — Loihi 2 (заглушка на будущее)
  - FPGABackend — HLS/SYCL (заглушка на будущее)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FieldState:
    entropy: float
    dissipation: float
    arousal: float
    gradient_drift: float
    spectral_search: float


@dataclass
class PhaseLock:
    subject: str
    object: str
    n: int
    m: int
    strength: float


class Backend(ABC):
    """Контракт физического слоя."""

    name: str = "abstract"

    # -- поле (Kuramoto) --
    @abstractmethod
    def create_field(self, nodes: List[str], edges: List[list]):
        """Возвращает объект поля (contour) для дальнейших операций."""
        ...

    @abstractmethod
    def step_field(self, field, dt: float, K0: float, use_fixed_point: bool = True):
        """Один шаг интегрирования."""
        ...

    @abstractmethod
    def get_phases(self, field) -> Dict[str, float]:
        """Текущие фазы {узел: θ}."""
        ...

    @abstractmethod
    def order_parameter(self, field, path: List[str]) -> float:
        """Когерентность подмножества узлов."""
        ...

    # -- топология --
    @abstractmethod
    def ricci_flow(self, field) -> Dict[str, Any]:
        """Офлайн-очистка графа (возвращает статус)."""
        ...

    # -- хеш для аудита --
    @abstractmethod
    def hash_phases(self, field) -> str:
        """Детерминированный хеш фаз (Q32.32)."""
        ...
