import os
import json
import shutil
import tempfile
from datetime import datetime
from typing import List, Tuple, Set, Dict, Any

from core.parser import LLMParser
from core.filters import clean_triplets

GRAPH_STORE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "graph_store.json")
GRAPH_BACKUP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "graph_backups")
MAX_BACKUPS = 15


class GraphStore:
    """
    Персистентное хранилище графа знаний (C1) + извлечение текста из файлов (A1/A2).
    Каждая save() автоматически создаёт версионную копию в graph_backups/.
    """

    # ---------- Персистентность ----------
    @staticmethod
    def load() -> Dict[str, Any]:
        if os.path.exists(GRAPH_STORE_PATH):
            try:
                with open(GRAPH_STORE_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data
            except Exception:
                pass
        return {
            "nodes": ["A", "B", "C", "D", "Ya", "SheltonStreet", "FirstSentience", "1stFormations"],
            "edges": [
                ["A", "B", 0.9, "owns"],
                ["B", "C", 0.8, "owns"],
                ["C", "Ya", 0.6, "owns"],
                ["A", "D", 0.2, "owns"],
                ["D", "Ya", 0.3, "owns"],
                ["1stFormations", "FirstSentience", 0.95, "certifiesAddressFor"],
                ["FirstSentience", "SheltonStreet", 0.99, "hasRegisteredOffice"],
            ],
            "offshore": ["B", "C", "1stFormations"],
            "version": 0,
            "updated_at": None,
        }

    @staticmethod
    def save(data: Dict[str, Any]):
        data["version"] = int(data.get("version", 0)) + 1
        data["updated_at"] = datetime.utcnow().isoformat()
        tmp_path = GRAPH_STORE_PATH + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        shutil.move(tmp_path, GRAPH_STORE_PATH)
        GraphStore._auto_backup(data.get("version", 0))

    # ---------- Авто-копии (защита от потери данных) ----------
    @staticmethod
    def _auto_backup(version: int):
        """Копирует текущий graph_store.json в graph_backups/, чистка до MAX_BACKUPS."""
        try:
            os.makedirs(GRAPH_BACKUP_DIR, exist_ok=True)
            if not os.path.exists(GRAPH_STORE_PATH):
                return
            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            dest = os.path.join(GRAPH_BACKUP_DIR, f"graph_store_v{version}_{ts}.json")
            if os.path.exists(dest):
                return
            shutil.copy2(GRAPH_STORE_PATH, dest)
            # чистка старых копий
            backups = sorted(
                os.path.join(GRAPH_BACKUP_DIR, f)
                for f in os.listdir(GRAPH_BACKUP_DIR)
                if f.startswith("graph_store_v") and f.endswith(".json")
            )
            for old in backups[:-MAX_BACKUPS]:
                try:
                    os.remove(old)
                except OSError:
                    pass
        except Exception as e:
            print(f"[GraphStore] backup warning: {e}")

    @staticmethod
    def list_backups() -> List[Dict[str, Any]]:
        """Возвращает список доступных резервных копий."""
        if not os.path.isdir(GRAPH_BACKUP_DIR):
            return []
        backups = []
        for f in sorted(os.listdir(GRAPH_BACKUP_DIR), reverse=True):
            if f.startswith("graph_store_v") and f.endswith(".json"):
                path = os.path.join(GRAPH_BACKUP_DIR, f)
                backups.append({
                    "file": f,
                    "size_bytes": os.path.getsize(path),
                    "modified": datetime.fromtimestamp(os.path.getmtime(path)).isoformat(),
                })
        return backups

    # ---------- Извлечение текста из файлов (A1) ----------
    @staticmethod
    def extract_text_from_bytes(filename: str, raw: bytes) -> str:
        ext = os.path.splitext(filename)[1].lower()
        try:
            if ext == ".pdf":
                return GraphStore._pdf_to_text(raw)
            if ext == ".docx":
                return GraphStore._docx_to_text(raw)
            if ext == ".json":
                return GraphStore._json_to_text(raw)
            if ext in (".csv", ".tsv"):
                return GraphStore._csv_to_text(raw, ext == ".tsv")
            # txt / md / html и всё остальное
            return raw.decode("utf-8", errors="replace")
        except Exception as e:
            return f"\nERROR: не удалось извлечь текст из {filename}: {e}"

    @staticmethod
    def _pdf_to_text(raw: bytes) -> str:
        import PyPDF2
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        try:
            reader = PyPDF2.PdfReader(tmp_path)
            pages = []
            for page in reader.pages:
                pages.append(page.extract_text() or "")
            return "\n".join(pages)
        finally:
            os.unlink(tmp_path)

    @staticmethod
    def _docx_to_text(raw: bytes) -> str:
        import docx
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        try:
            doc = docx.Document(tmp_path)
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
            return "\n".join(parts)
        finally:
            os.unlink(tmp_path)

    @staticmethod
    def _json_to_text(raw: bytes) -> str:
        data = json.loads(raw.decode("utf-8", errors="replace"))
        return json.dumps(data, ensure_ascii=False, indent=2)

    @staticmethod
    def _csv_to_text(raw: bytes, tsv: bool = False) -> str:
        import csv
        import io
        sep = "\t" if tsv else ","
        text = raw.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(text), delimiter=sep)
        rows = [" | ".join(row) for row in reader]
        return "\n".join(rows)

    # ---------- Загрузка по URL (A2) ----------
    @staticmethod
    def fetch_url_text(url: str, timeout: int = 30) -> Tuple[bool, str]:
        import requests
        try:
            resp = requests.get(url, timeout=timeout, headers={
                "User-Agent": "Mozilla/5.0 (compatible; AdvisorOSRA/1.0)"
            })
            resp.raise_for_status()
        except Exception as e:
            return False, f"Ошибка скачивания {url}: {e}"

        ctype = resp.headers.get("Content-Type", "")
        filename = url.split("/")[-1].split("?")[0] or "document"

        if "pdf" in ctype or filename.lower().endswith(".pdf"):
            return True, GraphStore.extract_text_from_bytes("doc.pdf", resp.content)
        if "json" in ctype or filename.lower().endswith(".json"):
            return True, GraphStore.extract_text_from_bytes("doc.json", resp.content)
        if "html" in ctype or filename.lower().endswith((".html", ".htm")):
            return True, GraphStore._html_to_text(resp.text)
        return True, resp.text

    @staticmethod
    def _html_to_text(html: str) -> str:
        import re
        # убираем script/style
        html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
        # заменяем теги на пробелы
        text = re.sub(r"<[^>]+>", " ", html)
        # сжимаем пробелы
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    # ---------- Триплеты из текста (через LLM, с чанкингом) ----------
    @staticmethod
    def chunk_text(text: str, max_chars: int = 2500) -> List[str]:
        """
        Разбивает текст на чанки по границам предложений/слов.
        Гарантирует прогресс: каждый следующий чанк начинается строго после предыдущего.
        """
        text = text.strip()
        if len(text) <= max_chars:
            return [text]
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + max_chars, len(text))
            if end < len(text):
                # Ищем границу предложения ТОЛЬКО в хвосте чанка (последние 300 символов)
                cut = text.rfind(". ", max(end - 300, start), end)
                if cut >= start + 400:
                    end = cut + 1
                else:
                    # fallback: граница слова
                    cut2 = text.rfind(" ", max(end - 100, start), end)
                    if cut2 >= start + 400:
                        end = cut2
            chunks.append(text[start:end])
            start = end
        return chunks

    @staticmethod
    def text_to_triplets(text: str, llm_parser: LLMParser) -> List[list]:
        all_triplets = []
        for chunk in GraphStore.chunk_text(text):
            triplets = llm_parser.parse_document_to_triplets(chunk)
            if isinstance(triplets, list):
                all_triplets.extend(triplets)
        # фильтрация шума (генерические предикаты, служебные сущности)
        return clean_triplets(all_triplets)
