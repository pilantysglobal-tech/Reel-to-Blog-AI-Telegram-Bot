from typing import Optional
import httpx
from app.config import settings
from app.services.llm.base import BaseLLMProvider
from app.utils.logger import logger

class NvidiaProvider(BaseLLMProvider):
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.effective_nvidia_key
        self.model = model or settings.NVIDIA_LLM_MODEL
        self.base_url = "https://integrate.api.nvidia.com/v1"

        if not self.api_key:
            raise ValueError("NVIDIA_API_KEY is not configured.")

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = False,
        temperature: float = 0.6
    ) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 4096
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        with httpx.Client(timeout=90.0) as client:
            resp = client.post(url, headers=headers, json=payload)

        if resp.status_code != 200:
            logger.error(f"NVIDIA NIM API Error ({resp.status_code}): {resp.text}")
            raise RuntimeError(f"NVIDIA API returned {resp.status_code}: {resp.text}")

        res_data = resp.json()
        try:
            return res_data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError) as e:
            logger.error(f"Malformed NVIDIA NIM response: {res_data}")
            raise RuntimeError(f"Could not parse NVIDIA response: {e}")
