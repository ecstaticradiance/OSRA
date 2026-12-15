import os
import re
import requests
import xml.etree.ElementTree as ET
from typing import List, Dict, Any

from core.graph_store import GraphStore
from core.engines import MathEngine

_UA = {"User-Agent": "AdvisorOSRA/1.0 (AI research agent; contact: admin@advisor.local)"}


class AgentTools:
    """
    Набор инструментов, доступных агенту (tool-calling).
    Агент сам решает, какой инструмент вызвать.
    """

    def __init__(self, nodes: List[str], edges: List[list], offshore: set):
        self.nodes = nodes
        self.edges = edges
        self.offshore = offshore
        self.math = MathEngine(nodes, edges)
        self.tavily_key = os.environ.get("TAVILY_API_KEY")

    # ---------- Поиск ----------
    def web_search(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """
        Поиск по всему вебу:
        1. Tavily (если есть ключ) — основной источник
        2. Wikipedia API (без ключа)
        3. Google News RSS (без ключа) — свежие результаты по всему вебу
        Возвращает список результатов {title, url, snippet}.
        """
        if self.tavily_key:
            res = self._search_tavily(query, max_results)
            if res.get("results"):
                return res

        results = []
        wiki = self._search_wikipedia(query, max_results)
        results.extend(wiki.get("results", []))
        news = self._search_google_news(query, max_results)
        results.extend(news.get("results", []))

        # дедупликация по URL
        seen = set()
        uniq = []
        for r in results:
            if r["url"] not in seen:
                seen.add(r["url"])
                uniq.append(r)
            if len(uniq) >= max_results:
                break
        return {"status": "ok" if uniq else "empty", "engine": "wikipedia+google_news",
                "results": uniq}

    def _search_tavily(self, query: str, max_results: int) -> Dict[str, Any]:
        try:
            r = requests.post(
                "https://api.tavily.com/search",
                json={"api_key": self.tavily_key, "query": query, "max_results": max_results},
                timeout=30,
            )
            r.raise_for_status()
            data = r.json()
            results = []
            for item in data.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                })
            return {"status": "ok", "engine": "tavily", "results": results}
        except Exception as e:
            return {"status": "error", "engine": "tavily", "results": [], "error": str(e)}

    def _search_wikipedia(self, query: str, max_results: int) -> Dict[str, Any]:
        try:
            r = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query", "list": "search", "srsearch": query,
                    "format": "json", "srlimit": min(max_results, 10),
                },
                headers=_UA, timeout=12,
            )
            r.raise_for_status()
            data = r.json()
            results = []
            for item in data.get("query", {}).get("search", []):
                title = item.get("title", "")
                url = f"https://en.wikipedia.org/wiki/{requests.utils.quote(title.replace(' ', '_'))}"
                # краткое описание
                snippet = item.get("snippet", "")
                snippet = snippet.replace('<span class="searchmatch">', "").replace("</span>", "")
                results.append({"title": title, "url": url, "snippet": snippet})
            return {"status": "ok", "engine": "wikipedia", "results": results}
        except Exception as e:
            return {"status": "error", "engine": "wikipedia", "results": [], "error": str(e)}

    def _search_google_news(self, query: str, max_results: int) -> Dict[str, Any]:
        """Поиск по Google News RSS (без API-ключа) — результат по всему вебу."""
        try:
            url = "https://news.google.com/rss/search"
            params = {"q": query, "hl": "ru", "gl": "RU", "ceid": "RU:ru"}
            r = requests.get(url, params=params, headers=_UA, timeout=10)
            r.raise_for_status()
            root = ET.fromstring(r.content)
            results = []
            for item in root.iter("item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                # описание приходит с HTML-тегами
                desc_raw = item.findtext("description") or ""
                desc = re.sub(r"<[^>]+>", "", desc_raw)
                desc = desc.replace("&nbsp;", " ").strip()
                if title and link:
                    results.append({
                        "title": title,
                        "url": link,
                        "snippet": desc[:300],
                        "published": pub_date,
                    })
            return {"status": "ok", "engine": "google_news", "results": results[:max_results]}
        except Exception as e:
            return {"status": "error", "engine": "google_news", "results": [], "error": str(e)}

    def add_fact(self, subject: str, predicate: str, obj: str, weight: float = 0.7) -> Dict[str, Any]:
        """
        Добавляет факт (триплет) в граф знаний. Используется агентом,
        когда из внешних источников получены достоверные данные.
        """
        s = str(subject).strip()
        p = str(predicate).strip()
        o = str(obj).strip()
        try:
            w = float(weight)
        except (ValueError, TypeError):
            w = 0.7
        if not s or not p or not o:
            return {"status": "error", "error": "subject/predicate/obj обязательны"}
        if s not in self.nodes:
            self.nodes.append(s)
        if o not in self.nodes:
            self.nodes.append(o)
        edge = [s, o, w, p]
        if edge not in self.edges:
            self.edges.append(edge)
            return {"status": "ok", "added": True,
                    "fact": {"subject": s, "predicate": p, "object": o, "weight": w}}
        return {"status": "ok", "added": False,
                "fact": {"subject": s, "predicate": p, "object": o, "weight": w}}

    # ---------- Загрузка страницы ----------
    def fetch_url(self, url: str) -> Dict[str, Any]:
        """Скачивает URL и извлекает текст (HTML/PDF/JSON)."""
        ok, text = GraphStore.fetch_url_text(url)
        if not ok:
            return {"status": "error", "error": text}
        return {"status": "ok", "text": text[:6000], "length": len(text)}

    # ---------- Граф ----------
    def graph_entity(self, entity: str) -> Dict[str, Any]:
        """Возвращает все связи сущности в графе знаний."""
        outgoing = [e for e in self.edges if e[0] == entity]
        incoming = [e for e in self.edges if e[1] == entity]
        return {
            "entity": entity,
            "in_graph": entity in self.nodes,
            "outgoing": [{"predicate": e[3], "object": e[1], "weight": e[2]} for e in outgoing[:20]],
            "incoming": [{"predicate": e[3], "subject": e[0], "weight": e[2]} for e in incoming[:20]],
            "offshore_flag": entity in self.offshore,
        }

    def graph_search_path(self, src: str, dst: str) -> Dict[str, Any]:
        """Поиск путей и долей контроля между двумя узлами."""
        share = self.math.compute_share(src, dst)
        return share

    def list_entities(self, limit: int = 30) -> Dict[str, Any]:
        return {"entities": self.nodes[:limit], "total": len(self.nodes)}
