"""DBSensor: факты из графа знаний (как источник)."""
from typing import List, Any

from core.sensor.base import Sensor, Fact


class DBSensor(Sensor):
    name = "db"

    def __init__(self, nodes=None, edges=None):
        self.nodes = nodes or []
        self.edges = edges or []

    def set_graph(self, nodes, edges):
        self.nodes = nodes
        self.edges = edges

    def extract(self, data: Any = None) -> List[Fact]:
        facts = []
        for e in self.edges:
            s, o, w, p = e[0], e[1], e[2], e[3]
            facts.append(Fact(
                subject=str(s),
                predicate=str(p),
                object=str(o),
                weight=float(w),
                source="graph_db",
                confidence=float(w),
                verified=True,
            ))
        return facts
