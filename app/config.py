import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # 1. Telegram Bot Settings
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_MODE: str = "polling"
    ALLOWED_TELEGRAM_USER_IDS: str = ""

    # 2. NVIDIA NIM Free Tier Settings (build.nvidia.com)
    LLM_PROVIDER: str = "nvidia"
    NVIDIA_API_KEY: str = ""
    NVIDIA_LLM_MODEL: str = "nvidia/nemotron-3.5-bolt-e4b"
    NVIDIA_AUDIO_MODEL: str = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"

    # 3. Groq Whisper & Fallback Settings
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    TRANSCRIPTION_BACKEND: str = "nvidia"  # "nvidia" | "groq_whisper"
    FALLBACK_TRANSCRIPTION_BACKEND: str = "groq_whisper"

    # 4. Delivery & Workflow
    OUTPUT_TARGET: str = "chat_only"
    DEFAULT_BLOG_LENGTH: int = 1000

    # 5. Instagram Cookies (Optional: bypass link blocks)
    COOKIES_FROM_BROWSER: str = ""
    INSTAGRAM_COOKIES_FILE: str = "cookies.txt"
    INSTAGRAM_SESSION_ID: str = ""

    # 6. Database & Storage
    DATABASE_URL: str = "sqlite:///./data/blogs.db"
    MEDIA_TEMP_DIR: str = "./temp_media"
    LOG_LEVEL: str = "INFO"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    @property
    def effective_nvidia_key(self) -> str:
        return self.NVIDIA_API_KEY.strip() if self.NVIDIA_API_KEY else ""

    @property
    def effective_groq_key(self) -> str:
        return self.GROQ_API_KEY.strip() if self.GROQ_API_KEY else ""

    @property
    def allowed_users(self) -> List[int]:
        if not self.ALLOWED_TELEGRAM_USER_IDS.strip():
            return []
        try:
            return [int(uid.strip()) for uid in self.ALLOWED_TELEGRAM_USER_IDS.split(",") if uid.strip()]
        except ValueError:
            return []

settings = Settings()
