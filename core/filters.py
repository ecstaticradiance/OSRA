"""
Фильтры шума при ингестии (Вариант: «чистый граф»).

Задача: не допускать в граф знаний служебные факты, извлечённые LLM
из веб-страниц (вики-термины, UI-элементы, слова-значения).
"""

import re
from typing import List, Any, Tuple, Dict

from core.entity_classifier import classify_entity

# ---------- Предикаты-шум: генерические + вики-служебные ----------
GENERIC_PREDICATES = {
    # генерические связки
    "is", "are", "was", "were", "has", "have", "had", "can", "could",
    "may", "might", "will", "would", "shall", "should", "be", "been",
    "being", "do", "does", "did", "not", "no", "yes", "an", "the", "a",
    # вики/UI-служебные
    "includes", "include", "including", "has section", "has sections",
    "supports", "support", "provides", "provide", "requires", "require",
    "contains", "contain", "offers", "offer", "uses", "use", "used for",
    "used in", "used to", "is used", "may be", "can be", "might be",
    "refers to", "refer to", "is a term", "means", "meaning", "defined as",
    "is defined", "has_feature", "has feature", "has_features", "has features",
    "includes_element", "includes element", "has_page_element", "has page element",
    "may be authenticated by", "consists of", "consist of", "relates to",
    "is about", "concerns", "regarding", "related to", "belongs to",
    "has_type", "has type", "type", "category", "categories", "navigation",
    "tool", "tools", "print", "export", "language", "languages", "edit",
    "view source", "read", "search", "external links", "references",
    "notes", "further reading", "see also", "bibliography", "sources",
    # шум из длинных статей
    "identified", "introduced", "product", "products", "service", "services",
    "brand", "brands", "logo", "slogan", "motto", "website", "headquarters",
    "founder", "founders", "key people", "key figures", "industry", "sector",
    "revenue", "operating income", "net income", "total assets", "total equity",
    "number of employees", "listings", "traded as", "isin", "founded",
    "launched", "released", "announced", "established", "created", "developed",
    "introduced in", "identified by", "classified as", "categorized as",
    "refers to a", "is a type of", "type of", "form of", "kind of",
    "has applications", "applications", "uses include", "examples include",
    "example of", "variants", "versions", "editions", "models", "generations",
}

# ---------- Сущности-шум (вики-термины, значения, элементы) ----------
NOISE_ENTITY_KEYWORDS = (
    "table of contents", "cookie", "search", "log in", "log out", "edit",
    "help", "contents", "toggle", "mobile view", "statistics", "languages",
    "web_article", "wikipedia", "download", "print", "cite", "external",
    "navigation", "main menu", "add topic", "about", "contact", "contribute",
    "current events", "random article", "what links here", "special pages",
    "permanent link", "page information", "wikidata item", "create a book",
    "download as pdf", "tools", "actions", "read", "view source",
    "move to sidebar", "hide", "jump to content", "user", "interface",
    "document", "article", "developers", "safety contacts",
    # слова-значения
    "yes", "no", "enabled", "disabled", "none", "true", "false",
    "n/a", "na", "null", "empty", "unknown", "неизвестно", "да", "нет",
    "page", "section", "paragraph", "text", "title", "header", "footer",
    "menu", "button", "link", "image", "logo", "icon", "video", "audio",
    "table", "list", "template", "sidebar", "content", "summary",
    "intro", "overview", "description", "definition", "example", "usage",
    "revision", "history", "diff", "metadata", "coordinates", "categories",
    "external", "sister", "portal", "timeline", "gallery", "maps",
)

_SHORT_WORD_MAX_LEN = 2


def is_noise_predicate(predicate: Any) -> bool:
    p = str(predicate).strip().lower()
    if p in GENERIC_PREDICATES:
        return True
    # короткие слова — почти всегда шум
    if len(p) <= _SHORT_WORD_MAX_LEN and p.isalpha():
        return True
    return False


def _contains_keyword(text: str, keyword: str) -> bool:
    """Короткие ключи матчим только целыми словами (\\b), длинные — подстрокой."""
    if len(keyword) <= 3:
        return bool(re.search(r"\b" + re.escape(keyword) + r"\b", text))
    return keyword in text


def is_noise_entity(entity: Any) -> bool:
    e = str(entity).strip().lower()
    if not e:
        return True
    if len(e) <= _SHORT_WORD_MAX_LEN and e.isalpha():
        return True
    return any(_contains_keyword(e, k) for k in NOISE_ENTITY_KEYWORDS)


# Предикаты, которые имеют смысл ТОЛЬКО между бизнес-сущностями
_BUSINESS_EDGE_PREDICATES = {
    "owns", "ownspercentof", "ownsstakein", "holdssharesin", "holds",
    "controls", "controlledby", "subsidiaryof", "parentof", "affiliatedwith",
    "partnerof", "investsin", "investedin", "acquired", "acquirer",
    "shareholderof", "beneficialownerof", "directorof", "has shareholder",
    "hasshareholder", "colocatedwith", "isaclientof", "providesservicesto",
    "memberof", "purchasedservice", "isregulatedby", "regulated by",
    "licensedby", "authorizedby", "registeredin", "incorporatedin",
    "registeredat", "registeredoffice", "hasregisteredoffice",
    "usesregisteredofficeaddress", "hascorrespondenceaddress", "hasaddress",
    "certifiesaddressfor", "hasjurisdiction", "locatedin", "basedin",
    "headquarteredin", "locatedat",
}

# Пара «other-other» с любым предикатом — почти всегда шум
_NOISE_PAIR_TYPES = {("other", "other")}


def is_meaningful_edge(subject: Any, predicate: Any, obj: Any) -> bool:
    """
    Смысловой фильтр ребра.

    Ребро осмысленно, если:
      - предикат входит в бизнес/гео/регуляторный набор, И
      - хотя бы один из концов — не «other» (или предикат явно гео/регуляторный).
    """
    p = str(predicate).strip().lower()
    if p in GENERIC_PREDICATES:
        return False
    if p not in _BUSINESS_EDGE_PREDICATES:
        # незнакомый предикат: пропускаем только если оба конца содержательны
        s_type = classify_entity(subject)
        o_type = classify_entity(obj)
        if (s_type, o_type) in _NOISE_PAIR_TYPES:
            return False
        if s_type == "other" and o_type == "other":
            return False
        return True
    return True


def clean_triplets(triplets: List[Any]) -> List[list]:
    """
    Фильтрует триплеты: отбрасывает шумовые предикаты и сущности.
    Ожидает формат [subject, predicate, object, weight] (или кортеж).
    """
    cleaned = []
    for t in triplets:
        if not isinstance(t, (list, tuple)) or len(t) < 3:
            continue
        s, p, o = str(t[0]), str(t[1]), str(t[2])
        if is_noise_predicate(p):
            continue
        if is_noise_entity(s) or is_noise_entity(o):
            continue
        if not is_meaningful_edge(s, p, o):
            continue
        try:
            w = float(t[3]) if len(t) >= 4 else 0.5
        except (ValueError, TypeError, IndexError):
            w = 0.5
        cleaned.append([s, p, o, w])
    return cleaned


def clean_edges(edges: List[Any]) -> List[list]:
    """
    Фильтрация рёбер ГРАФА (формат [subject, object, weight, predicate]).
    Отбрасывает рёбра с шумовыми предикатами или сущностями.
    """
    cleaned = []
    for e in edges:
        if not isinstance(e, (list, tuple)) or len(e) < 4:
            continue
        s, o, w, p = e[0], e[1], e[2], e[3]
        if is_noise_predicate(p):
            continue
        if is_noise_entity(s) or is_noise_entity(o):
            continue
        if not is_meaningful_edge(s, p, o):
            continue
        try:
            w = float(w)
        except (ValueError, TypeError):
            w = 0.5
        cleaned.append([s, o, w, p])
    return cleaned


def clean_graph(nodes: List[str], edges: List[Any]) -> Tuple[List[str], List[list], Dict[str, int]]:
    """
    Полная очистка графа:
    - отбрасывает рёбра с шумовыми предикатами/сущностями;
    - удаляет изолированные узлы.
    Возвращает (new_nodes, new_edges, stats).
    """
    clean_edges_out = clean_edges(edges)
    used_nodes = set()
    for e in clean_edges_out:
        used_nodes.add(e[0])
        used_nodes.add(e[1])
    new_nodes = [n for n in nodes if n in used_nodes]
    stats = {
        "edges_removed": len(edges) - len(clean_edges_out),
        "nodes_removed": len(nodes) - len(new_nodes),
    }
    return new_nodes, clean_edges_out, stats
