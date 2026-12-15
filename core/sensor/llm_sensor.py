"""LLMSensor: LLM-извлечение фактов с верификацией цитат (temperature=0)."""
from typing import List, Any, Tuple

from core.sensor.base import Sensor, Fact
from core.parser import LLMParser
from core.filters import clean_triplets


class LLMSensor(Sensor):
    name = "llm"

    def __init__(self):
        self.parser = LLMParser()

    def extract(self, data: Any) -> List[Fact]:
        text = str(data)
        triplets = self.parser.parse_document_to_triplets(text)
        triplets = clean_triplets(triplets)
        facts = []
        for t in triplets:
            s, p, o, w = t[0], t[1], t[2], t[3]
            facts.append(Fact(
                subject=str(s),
                predicate=str(p),
                object=str(o),
                weight=float(w),
                source="llm_sensor",
                context=text[:300],
                confidence=float(w),
            ))
        return facts

    def verify(self, fact: Fact) -> Tuple[bool, float]:
        """
        Верификация: цитата (контекст) должна содержать субъекта и объект.
        Если нет — уверенность снижается.
        """
        ctx = (fact.context or "").lower()
        s = fact.subject.lower()
        o = fact.object.lower()
        if s in ctx and o in ctx:
            return True, min(1.0, fact.confidence + 0.05)
        return True, max(0.3, fact.confidence - 0.2)
