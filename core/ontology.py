import re
from typing import List, Dict, Any, Tuple

from core.engines import SemanticProbe

# ---------- Гео-словари (уменьшенная, но рабочая онтология) ----------

# город -> страна
COUNTRY_OF_CITY = {
    "london": "United Kingdom",
    "zurich": "Switzerland",
    "zürich": "Switzerland",
    "new york": "United States",
    "new york city": "United States",
    "paris": "France",
    "berlin": "Germany",
    "frankfurt": "Germany",
    "singapore": "Singapore",
    "hong kong": "Hong Kong",
    "nicosia": "Cyprus",
    "limassol": "Cyprus",
    "georgetown": "Cayman Islands",
    "road town": "British Virgin Islands",
    "hong kong sar": "Hong Kong",
}

# страна -> юрисдикция регистрации (для Companies House и аналогов)
JURISDICTION_OF_COUNTRY = {
    "united kingdom": "England & Wales",
    "england": "England & Wales",
    "wales": "England & Wales",
    "united states": "United States",
    "switzerland": "Switzerland",
    "cyprus": "Cyprus",
    "cayman islands": "Cayman Islands",
    "british virgin islands": "British Virgin Islands",
    "hong kong": "Hong Kong",
    "singapore": "Singapore",
}

# Юрисдикции, считающиеся офшорными/налоговыми убежищами
OFFSHORE_JURISDICTIONS = {
    "cyprus", "cayman islands", "british virgin islands", "bermuda",
    "delaware", "jersey", "guernsey", "isle of man", "malta",
    "luxembourg", "panama", "belize", "vanuatu", "samoa",
    "marshall islands", "nauru", "mauritius", "seychelles",
    "dubai", "hong kong", "labuan", "gibraltar", "liechtenstein",
    "monaco", "andorra", "st. kitts", "st. lucia", "dominica",
}


def is_offshore_jurisdiction(name: str) -> bool:
    return str(name).strip().lower() in OFFSHORE_JURISDICTIONS

# Адресные маркеры улиц, по которым опознаём адрес-узел
_STREET_MARKERS = (
    "street", "st ", "avenue", "ave", "road", "rd ", "lane", "boulevard",
    "blvd", "square", "court", "ct ", "drive", "dr ", "building", "house",
    "gardens", "place", "way", "close", "terrace", "crescent",
)

_ADDRESS_PREDICATES = {
    "hasaddress", "hasregisteredoffice", "usesregisteredofficeaddress",
    "hascorrespondenceaddress", "registeredat", "registeredin", "locatedat",
    "locatedin", "basedin", "basedat", "officeat", "certifiesaddressfor",
}


class OntologyEngine:
    """
    Вариант 2: Онтологическое обогащение графа.

    Правила вывода:
    1. Адресные узлы -> город (locatedIn).
    2. Город -> страна (locatedIn).
    3. Страна -> юрисдикция (hasJurisdiction).
    4. Co-location: субъекты с общим адресом -> inferred-связь (colocatedWith).
    """

    def __init__(self):
        self.added_facts: List[Dict[str, Any]] = []

    @staticmethod
    def detect_offshore(nodes) -> set:
        """Возвращает множество узлов-офшорных юрисдикций из списка узлов."""
        return {n for n in nodes if is_offshore_jurisdiction(n)}

    def _detect_city(self, text: str) -> str | None:
        low = text.lower()
        for city, _ in COUNTRY_OF_CITY.items():
            # точное вхождение города как слова
            if re.search(r"\b" + re.escape(city) + r"\b", low):
                return city.title()
        return None

    def _find_node(self, nodes: List[str], target_norm: str) -> str | None:
        for n in nodes:
            if SemanticProbe.normalize_entity(n) == target_norm:
                return n
        return None

    def enrich(self, nodes: List[str], edges: List[list]):
        """
        Возвращает (new_nodes, new_edges, added_facts).
        Не изменяет исходные списки: возвращает копии с добавленными фактами.
        """
        new_nodes = list(nodes)
        # рёбра храним как (s, o, w, p, source_tag)
        new_edges = [list(e) + ["base"] for e in edges]
        added: List[Dict[str, Any]] = []

        def ensure_node(name: str) -> str:
            norm = SemanticProbe.normalize_entity(name)
            existing = self._find_node(new_nodes, norm)
            if existing:
                return existing
            new_nodes.append(name)
            return name

        def add_edge(s: str, p: str, o: str, w: float, tag: str):
            if s == o:
                return
            edge = [s, o, w, p, tag]
            edge_no_tag = edge[:4]
            # проверяем существование по части без тега — защита от дублей при повторном enrich
            if edge_no_tag not in [e[:4] for e in new_edges]:
                new_edges.append(edge)
                added.append({"subject": s, "predicate": p, "object": o,
                             "weight": w, "source": tag})

        # ---------- 1. Адреса -> город ----------
        address_nodes = [n for n in new_nodes if SemanticProbe.is_address_like(n)]
        for addr in address_nodes:
            city = self._detect_city(addr)
            if not city:
                continue
            c_node = ensure_node(city)
            norm_city = SemanticProbe.normalize_entity(city)
            # если город ещё не связан со страной — добавим
            country = COUNTRY_OF_CITY.get(norm_city)
            add_edge(addr, "locatedIn", c_node, 0.9, "ontology:address->city")
            if country:
                country_norm = SemanticProbe.normalize_entity(country)
                g_node = ensure_node(country)
                add_edge(c_node, "locatedIn", g_node, 1.0, "ontology:city->country")
                juris = JURISDICTION_OF_COUNTRY.get(country_norm)
                if juris:
                    j_node = ensure_node(juris)
                    add_edge(g_node, "hasJurisdiction", j_node, 1.0, "ontology:country->jurisdiction")
                    # упрощение: город -> юрисдикция напрямую
                    add_edge(c_node, "hasJurisdiction", j_node, 0.85, "ontology:city->jurisdiction")

        # ---------- 2. Просто «город» и «страна» из списка узлов (без адреса) ----------
        for n in list(new_nodes):
            norm_n = SemanticProbe.normalize_entity(n)
            if norm_n in COUNTRY_OF_CITY:
                country = COUNTRY_OF_CITY[norm_n]
                country_norm = SemanticProbe.normalize_entity(country)
                g_node = ensure_node(country)
                add_edge(n, "locatedIn", g_node, 1.0, "ontology:city->country")
                juris = JURISDICTION_OF_COUNTRY.get(country_norm)
                if juris:
                    j_node = ensure_node(juris)
                    add_edge(g_node, "hasJurisdiction", j_node, 1.0, "ontology:country->jurisdiction")
                    add_edge(n, "hasJurisdiction", j_node, 0.85, "ontology:city->jurisdiction")
            elif norm_n in JURISDICTION_OF_COUNTRY:
                # страна в списке узлов — добавим юрисдикцию
                juris = JURISDICTION_OF_COUNTRY[norm_n]
                j_node = ensure_node(juris)
                add_edge(n, "hasJurisdiction", j_node, 1.0, "ontology:country->jurisdiction")

        # ---------- 3. Co-location: субъекты с общим адресом ----------
        address_holders: Dict[str, List[str]] = {}
        for e in new_edges:
            s, o, w, p, tag = e[0], e[1], e[2], e[3], e[4]
            pred_norm = str(p).strip().lower()
            if pred_norm in _ADDRESS_PREDICATES and SemanticProbe.is_address_like(o):
                address_holders.setdefault(o, []).append(s)

        colocation_edges = 0
        for addr, holders in address_holders.items():
            if len(holders) < 2:
                continue
            uniq = []
            seen = set()
            for h in holders:
                if h not in seen:
                    seen.add(h)
                    uniq.append(h)
            for i in range(len(uniq)):
                for j in range(i + 1, len(uniq)):
                    e1, e2 = uniq[i], uniq[j]
                    # не дублируем уже существующие связи
                    has_link = any(
                        (x[0] == e1 and x[1] == e2) or (x[0] == e2 and x[1] == e1)
                        for x in new_edges
                    )
                    if not has_link and colocation_edges < 200:
                        add_edge(e1, "colocatedWith", e2, 0.4, "ontology:colocation")
                        colocation_edges += 1

        self.added_facts = added
        # возвращаем без тега source (совместимость с форматом графа)
        clean_edges = [e[:4] for e in new_edges]
        return new_nodes, clean_edges, added
