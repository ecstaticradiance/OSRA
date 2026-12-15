import uuid
import threading
from typing import Dict, Any

from core.parser import LLMParser
from core.graph_store import GraphStore


class IngestWorker:
    """
    Фоновый менеджер задач ингестии (файлы/URL).
    Задачи выполняются в отдельных потоках; статус опрашивается через task_id.
    """

    def __init__(self, add_triplets_cb):
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._add_triplets = add_triplets_cb

    def submit_text(self, text: str, source_note: str) -> str:
        task_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._tasks[task_id] = {"status": "running"}
        def work():
            parser = LLMParser()
            triplets = GraphStore.text_to_triplets(text, parser)
            added, total_edges = self._add_triplets(triplets, source_note)
            with self._lock:
                self._tasks[task_id] = {
                    "status": "done",
                    "triplets_added": added,
                    "triplets_total": len(triplets),
                    "total_edges": total_edges,
                }
        threading.Thread(target=work, daemon=True).start()
        return task_id

    def submit_url(self, url: str) -> str:
        task_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._tasks[task_id] = {"status": "running", "url": url}

        def work():
            ok, text = GraphStore.fetch_url_text(url)
            if not ok:
                with self._lock:
                    self._tasks[task_id] = {"status": "error", "detail": text}
                return
            parser = LLMParser()
            triplets = GraphStore.text_to_triplets(text, parser)
            added, total_edges = self._add_triplets(triplets, f"url:{url}")
            with self._lock:
                self._tasks[task_id] = {
                    "status": "done",
                    "url": url,
                    "extracted_chars": len(text),
                    "triplets_added": added,
                    "triplets_total": len(triplets),
                    "total_edges": total_edges,
                }
        threading.Thread(target=work, daemon=True).start()
        return task_id

    def submit_file(self, filename: str, raw: bytes) -> str:
        task_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._tasks[task_id] = {"status": "running", "filename": filename}

        def work():
            text = GraphStore.extract_text_from_bytes(filename, raw)
            if text.startswith("\nERROR:"):
                with self._lock:
                    self._tasks[task_id] = {"status": "error", "detail": text.strip()}
                return
            parser = LLMParser()
            triplets = GraphStore.text_to_triplets(text, parser)
            added, total_edges = self._add_triplets(triplets, f"file:{filename}")
            with self._lock:
                self._tasks[task_id] = {
                    "status": "done",
                    "filename": filename,
                    "extracted_chars": len(text),
                    "triplets_added": added,
                    "triplets_total": len(triplets),
                    "total_edges": total_edges,
                }
        threading.Thread(target=work, daemon=True).start()
        return task_id

    def get_status(self, task_id: str) -> Dict[str, Any]:
        with self._lock:
            return dict(self._tasks.get(task_id, {"status": "not_found"}))
