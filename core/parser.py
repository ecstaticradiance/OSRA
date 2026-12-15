import json
from core.llm import LLMClient


class LLMParser:
    """
    Модуль ингестии: использует LLM (Mercury 2 / OpenAI-совместимый API)
    как парсер неструктурированных документов в триплеты графа знаний.
    """
    def __init__(self):
        self.llm = LLMClient()

    def parse_document_to_triplets(self, document_text: str):
        if not self.llm.available:
            print("[LLM Parser MOCK] Active. Set MERCURY_API_KEY in .env for live API calls.")
            return [
                ("1stFormations", "certifiesAddressFor", "FirstSentience", 0.95),
                ("FirstSentience", "hasRegisteredOffice", "SheltonStreet", 0.99)
            ]

        prompt = f"""
You are a strict data extraction engine. Extract semantic knowledge triplets (Subject, Predicate, Object, Weight) from the legal/corporate document below.
Output ONLY a valid JSON list of lists: [["Subject", "Predicate", "Object", weight_float], ...]
No markdown formatting, no explanations, strictly raw JSON.

Document:
{document_text}
"""
        try:
            text = self.llm.complete(prompt, max_tokens=2048)
            if not text:
                return []
            text = text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:].strip()
            parsed = json.loads(text)
            return self._normalize_triplets(parsed)
        except Exception as e:
            repaired = self._repair_json(text, e)
            if repaired is not None:
                return self._normalize_triplets(repaired)
            print(f"[LLM Parsing Error]: {str(e)[:100]}")
            return []

    @staticmethod
    def _repair_json(text: str, err) -> object:
        """
        Пытается восстановить обрезанный JSON от LLM
        (например, недостающие закрывающие скобки).
        """
        if not text:
            return None
        stripped = text.strip()
        try:
            if stripped.startswith("["):
                # пробуем закрыть массив
                attempt = stripped.rstrip(",]")
                for closer in ("]", "}]", "}]]"):
                    try:
                        return json.loads(attempt + closer)
                    except Exception:
                        continue
        except Exception:
            pass
        return None

    @staticmethod
    def _normalize_triplets(parsed) -> list:
        """
        Приводит ответ LLM к каноническому виду:
        [["Subject", "Predicate", "Object", weight_float], ...]
        Поддерживает: плоские списки, списки словарей, смешанные форматы.
        """
        if not isinstance(parsed, list):
            return []
        normalized = []
        for item in parsed:
            if isinstance(item, dict):
                s = item.get("subject") or item.get("s") or item.get("Subject")
                p = item.get("predicate") or item.get("p") or item.get("Predicate")
                o = item.get("object") or item.get("o") or item.get("Object")
                w = item.get("weight") or item.get("w") or item.get("Weight") or 0.5
                if s is not None and p is not None and o is not None:
                    try:
                        w = float(w)
                    except (ValueError, TypeError):
                        w = 0.5
                    normalized.append([str(s), str(p), str(o), w])
            elif isinstance(item, (list, tuple)) and len(item) >= 4:
                s, p, o, w = item[0], item[1], item[2], item[3]
                try:
                    w = float(w)
                except (ValueError, TypeError):
                    w = 0.5
                normalized.append([str(s), str(p), str(o), w])
            elif isinstance(item, (list, tuple)) and len(item) == 3:
                s, p, o = item[0], item[1], item[2]
                normalized.append([str(s), str(p), str(o), 0.5])
        return normalized
