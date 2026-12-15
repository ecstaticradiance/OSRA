"""
Sensor-абстракция: сенсоры внешнего мира.

Каждый сенсор:
  - extract(input) -> List[Fact]  (извлечение фактов)
  - verify(fact) -> (bool, float) (верификация: принят ли факт, уверенность)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, List, Tuple, Optional


@dataclass
class Fact:
    subject: str
    predicate: str
    object: str
    weight: float = 0.5
    source: str = ""
    context: str = ""          # цитата/контекст для верификации
    verified: Optional[bool] = None
    confidence: float = 0.0


class Sensor(ABC):
    name: str = "abstract"

    @abstractmethod
    def extract(self, data: Any) -> List[Fact]:
        """Извлекает факты из входных данных (текст/граф/документ)."""
        ...

    def verify(self, fact: Fact) -> Tuple[bool, float]:
        """Проверяет факт. Возвращает (принят, уверенность)."""
        return True, fact.confidence
