"""RegexSensor: быстрое извлечение фактов по паттернам (без LLM)."""
import re
from typing import List, Any

from core.sensor.base import Sensor, Fact

# Паттерны: "X owns Y", "X is registered in Y", "X is a subsidiary of Y"
_PATTERNS = [
    (re.compile(r"([A-ZА-Я][\w &'\-]{2,60})\s+owns\s+([A-ZА-Я][\w &'\-]{2,60})", re.I),
     "owns", 0.8),
    (re.compile(r"([A-ZА-Я][\w &'\-]{2,60})\s+(?:is|are)\s+registered\s+in\s+([A-ZА-Я][\w &'\-]{2,60})", re.I),
     "registeredIn", 0.9),
    (re.compile(r"([A-ZА-Я][\w &'\-]{2,60})\s+(?:is|are)\s+(?:a|an)\s+subsidiary\s+of\s+([A-ZА-Я][\w &'\-]{2,60})", re.I),
     "subsidiaryOf", 0.85),
    (re.compile(r"([A-ZА-Я][\w &'\-]{2,60})\s+(?:is|are)\s+based\s+in\s+([A-ZА-Я][\w &'\-]{2,60})", re.I),
     "basedIn", 0.85),
    (re.compile(r"([A-ZА-Я][\w &'\-]{2,60})\s+(?:is|are)\s+regulated\s+by\s+([A-ZА-Я][\w &'\-]{2,60})", re.I),
     "regulatedBy", 0.9),
]


class RegexSensor(Sensor):
    name = "regex"

    def extract(self, data: Any) -> List[Fact]:
        text = str(data)
        facts = []
        for pattern, predicate, weight in _PATTERNS:
            for m in pattern.finditer(text):
                subj, obj = m.group(1).strip(), m.group(2).strip()
                if subj.lower() == obj.lower():
                    continue
                facts.append(Fact(
                    subject=subj,
                    predicate=predicate,
                    object=obj,
                    weight=weight,
                    source="regex_sensor",
                    context=text[max(0, m.start() - 40):m.end() + 40],
                    confidence=weight,
                ))
        return facts
