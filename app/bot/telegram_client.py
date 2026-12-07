import os
from typing import Optional, Dict, Any, List
import httpx
from app.config import settings
from app.utils.logger import logger

class TelegramClient:
    def __init__(self, token: Optional[str] = None):
        self.token = token or settings.TELEGRAM_BOT_TOKEN
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.file_url = f"https://api.telegram.org/file/bot{self.token}"

    def is_configured(self) -> bool:
        return bool(self.token and len(self.token) > 10 and ":" in self.token)

    async def send_message(
        self,
        chat_id: int,
        text: str,
        parse_mode: Optional[str] = "HTML",
        reply_markup: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        url = f"{self.base_url}/sendMessage"
        payload = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                if "can't parse entities" in resp.text:
                    payload.pop("parse_mode", None)
                    retry = await client.post(url, json=payload)
                    return retry.json()
                logger.error(f"Telegram send_message error: {resp.text}")
            return resp.json()

    async def send_chunked_message(self, chat_id: int, text: str, max_chunk: int = 3800) -> List[Dict[str, Any]]:
        """Splits long articles into clean paragraph-based messages within Telegram's 4096 character limit."""
        if len(text) <= max_chunk:
            res = await self.send_message(chat_id=chat_id, text=text, parse_mode=None)
            return [res]

        chunks = []
        paragraphs = text.split("\n\n")
        current_chunk = ""

        for p in paragraphs:
            if len(current_chunk) + len(p) + 2 > max_chunk:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                if len(p) > max_chunk:
                    for i in range(0, len(p), max_chunk):
                        chunks.append(p[i:i + max_chunk])
                    current_chunk = ""
                else:
                    current_chunk = p + "\n\n"
            else:
                current_chunk += p + "\n\n"

        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        results = []
        total = len(chunks)
        for idx, chunk in enumerate(chunks, start=1):
            header = f"📖 <b>Blog Content (Part {idx}/{total}):</b>\n\n" if total > 1 else "📖 <b>Full Blog Article:</b>\n\n"
            res = await self.send_message(chat_id=chat_id, text=header + chunk, parse_mode="HTML")
            results.append(res)
        return results

    async def send_document(self, chat_id: int, file_bytes: bytes, filename: str, caption: Optional[str] = None) -> Dict[str, Any]:
        """Sends downloadable markdown file directly in chat."""
        url = f"{self.base_url}/sendDocument"
        files = {"document": (filename, file_bytes)}
        data = {"chat_id": chat_id}
        if caption:
            data["caption"] = caption
            data["parse_mode"] = "HTML"

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, data=data, files=files)
            return resp.json()

    async def edit_message_text(self, chat_id: int, message_id: int, text: str, parse_mode: str = "HTML") -> Dict[str, Any]:
        url = f"{self.base_url}/editMessageText"
        payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": True}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            return resp.json()

    async def download_file_by_id(self, file_id: str) -> bytes:
        url = f"{self.base_url}/getFile?file_id={file_id}"
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(url)
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"Could not get file details: {data}")
            file_path = data["result"]["file_path"]
            file_resp = await client.get(f"{self.file_url}/{file_path}")
            return file_resp.content

    async def get_updates(self, offset: int = 0, timeout: int = 25) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/getUpdates"
        params = {"offset": offset, "timeout": timeout}
        async with httpx.AsyncClient(timeout=timeout + 5) as client:
            resp = await client.get(url, params=params)
            if resp.status_code == 200:
                return resp.json().get("result", [])
            return []

telegram_client = TelegramClient()
