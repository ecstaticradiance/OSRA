import os
from dotenv import load_dotenv

load_dotenv()

try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

# Кэш: создание OpenAI-клиента (httpx/SSL-контекст) тяжёлое и может
# подолгу инициализироваться — переиспользуем один экземпляр.
_SHARED_LLM_CLIENT = None


class LLMClient:
    """
    Единый LLM-клиент для Advisor (OpenAI-совместимый).
    По умолчанию: API Mercury (Inception) — model mercury-3.
    Клиент создаётся один раз и переиспользуется (кэш).
    """
    def __init__(self):
        global _SHARED_LLM_CLIENT
        self.api_key = os.environ.get("MERCURY_API_KEY") or os.environ.get("OPENAI_API_KEY")
        self.base_url = os.environ.get("MERCURY_BASE_URL", "https://api.inceptionlabs.ai/v1")
        self.model = os.environ.get("MERCURY_MODEL", "mercury-3")
        self.client = None
        if HAS_OPENAI and self.api_key and self.api_key != "your_actual_mercury_api_key_here":
            if _SHARED_LLM_CLIENT is not None:
                self.client = _SHARED_LLM_CLIENT
                return
            try:
                self.client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=60.0, max_retries=1)
                _SHARED_LLM_CLIENT = self.client
            except Exception as e:
                print(f"[LLM Warning] init failed: {e}")

    @property
    def available(self) -> bool:
        return self.client is not None

    def complete(self, prompt: str, system: str = None, max_tokens: int = 2048) -> str:
        """Выполняет chat completion и возвращает текст ответа (или пустую строку)."""
        if not self.client:
            return ""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
            )
            return resp.choices[0].message.content or ""
        except Exception as e:
            print(f"[LLM Error] {type(e).__name__}: {str(e)[:200]}")
            return ""
