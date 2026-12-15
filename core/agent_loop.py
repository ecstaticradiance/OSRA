import json
from typing import List, Dict, Any

from core.llm import LLMClient
from core.tools import AgentTools

SYSTEM_PROMPT = """Ты — Advisor, агент принятия решений с гибридной волново-семантической архитектурой (OSRA).

Ты работаешь с инструментами (tools). Используй их для получения РЕАЛЬНЫХ данных:
- web_search: поиск по интернету (Wikipedia/Tavily), когда нужны внешние факты
- fetch_url: скачать конкретную страницу
- graph_entity: узнать, что известно об сущности в графе знаний
- graph_search_path: посчитать долю контроля/пути между двумя сущностями
- list_entities: посмотреть доступные сущности

Правила:
1. НЕ выдумывай факты. Если не знаешь — сначала вызови инструмент.
2. Если вопрос требует расчёта — используй graph_search_path.
3. В финальном ответе опирайся ТОЛЬКО на данные, полученные от инструментов.
4. Отвечай на языке вопроса.
"""

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Поиск информации в интернете по запросу. Возвращает список результатов (title, url, snippet).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Поисковый запрос"},
                    "max_results": {"type": "integer", "description": "Максимум результатов", "minimum": 1, "maximum": 10},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "Скачать страницу по URL и извлечь текст.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "Полный URL страницы"}},
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_entity",
            "description": "Получить связи сущности в графе знаний (входящие/исходящие).",
            "parameters": {
                "type": "object",
                "properties": {"entity": {"type": "string", "description": "Имя сущности"}},
                "required": ["entity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_search_path",
            "description": "Найти пути и посчитать суммарную долю контроля между двумя сущностями.",
            "parameters": {
                "type": "object",
                "properties": {
                    "src": {"type": "string", "description": "Исходная сущность"},
                    "dst": {"type": "string", "description": "Целевая сущность"},
                },
                "required": ["src", "dst"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_entities",
            "description": "Перечислить доступные сущности в графе знаний.",
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer", "description": "Ограничение количества"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_fact",
            "description": "Добавить подтверждённый факт (триплет) в граф знаний. Используй после получения надёжных данных из поиска.",
            "parameters": {
                "type": "object",
                "properties": {
                    "subject": {"type": "string", "description": "Субъект (сущность-источник)"},
                    "predicate": {"type": "string", "description": "Предикат (тип связи)"},
                    "obj": {"type": "string", "description": "Объект (сущность-приёмник)"},
                    "weight": {"type": "number", "description": "Вес уверенности 0..1", "minimum": 0, "maximum": 1},
                },
                "required": ["subject", "predicate", "obj"],
            },
        },
    },
]


class LLMAgent:
    """
    Агентный цикл с tool-calling (OpenAI-совместимый API).
    Модель сама решает, какие инструменты вызывать; мы исполняем их
    и возвращаем результаты, пока модель не даст финальный ответ.
    """

    def __init__(self, llm: LLMClient, tools: AgentTools, max_iterations: int = 5):
        self.llm = llm
        self.tools = tools
        self.max_iterations = max_iterations

    def run(self, user_message: str) -> Dict[str, Any]:
        if not self.llm.client:
            return {"status": "error", "answer": "LLM клиент недоступен (проверьте MERCURY_API_KEY).",
                    "calls": []}

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]
        calls_log = []

        # защита от циклических повторных вызовов
        seen_calls = set()

        for step in range(self.max_iterations):
            try:
                resp = self.llm.client.chat.completions.create(
                    model=self.llm.model,
                    messages=messages,
                    tools=TOOL_SCHEMAS,
                    tool_choice="auto",
                    max_tokens=1600,
                )
            except Exception as e:
                return {"status": "error", "answer": f"Ошибка LLM: {str(e)[:200]}", "calls": calls_log}

            msg = resp.choices[0].message

            # нет вызовов инструментов -> финальный ответ
            if not getattr(msg, "tool_calls", None):
                return {"status": "ok", "answer": msg.content or "", "calls": calls_log}

            # проверка на повторные одинаковые вызовы (цикл)
            signature = tuple(
                (tc.function.name, tc.function.arguments or "")
                for tc in msg.tool_calls
            )
            if signature in seen_calls:
                return {"status": "ok",
                        "answer": (msg.content or "") + (
                            "\n\n[цикл инструментов прерван системой]" if msg.content else "[агент зациклился; ответ не получен]"
                        ),
                        "calls": calls_log}
            seen_calls.add(signature)

            # выполняем инструменты
            assistant_tool_calls = []
            for tc in msg.tool_calls:
                fn_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except Exception:
                    args = {}
                calls_log.append({"tool": fn_name, "args": args})

                handler = getattr(self.tools, fn_name, None)
                if handler is None:
                    result = {"status": "error", "error": f"Неизвестный инструмент {fn_name}"}
                else:
                    try:
                        result = handler(**args)
                    except Exception as e:
                        result = {"status": "error", "error": str(e)[:200]}

                assistant_tool_calls.append({
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": fn_name, "arguments": tc.function.arguments or "{}"},
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False)[:4000],
                })

            # сообщение ассистента с фактом вызова инструментов (требование API)
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": assistant_tool_calls,
            })

        return {"status": "error", "answer": "Достигнут лимит итераций агента.",
                "calls": calls_log}
