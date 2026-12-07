from typing import Optional
from app.config import settings
from app.services.llm.base import BaseLLMProvider
from app.services.llm.nvidia_provider import NvidiaProvider
from app.utils.logger import logger

class GroqFallbackProvider(BaseLLMProvider):
    def __init__(self):
        import httpx
        self.api_key = settings.GROQ_API_KEY
        self.model = settings.GROQ_MODEL
        self.base_url = "https://api.groq.com/openai/v1"

    def generate(self, prompt: str, system_prompt: Optional[str] = None, json_mode: bool = False, temperature: float = 0.7) -> str:
        import httpx
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {"model": self.model, "messages": messages, "temperature": temperature}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        with httpx.Client(timeout=90.0) as client:
            resp = client.post(url, headers=headers, json=payload)
        res_data = resp.json()
        return res_data["choices"][0]["message"]["content"].strip()

def get_llm_provider(provider_name: Optional[str] = None) -> BaseLLMProvider:
    chosen = (provider_name or settings.LLM_PROVIDER).lower()

    if chosen == "nvidia" and settings.NVIDIA_API_KEY:
        return NvidiaProvider()

    if chosen == "groq" and settings.GROQ_API_KEY:
        return GroqFallbackProvider()

    # Fallback order
    if settings.NVIDIA_API_KEY:
        return NvidiaProvider()
    if settings.GROQ_API_KEY:
        return GroqFallbackProvider()

    raise ValueError("No valid AI provider key configured in .env (NVIDIA_API_KEY or GROQ_API_KEY).")
