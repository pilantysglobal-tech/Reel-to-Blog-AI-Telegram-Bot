import os
import base64
import json
import time
import shutil
import subprocess
import httpx
from typing import Tuple, Optional
from app.config import settings
from app.utils.logger import logger

class TranscriptionError(Exception):
    pass

class AudioTranscriber:
    def __init__(self):
        self.nvidia_api_key = settings.effective_nvidia_key
        self.groq_api_key = settings.effective_groq_key

    def transcribe(self, audio_file_path: str, backend: Optional[str] = None) -> Tuple[str, str]:
        """
        Transcribes speech from audio/video file.
        Returns: (transcript_text, detected_language)
        """
        chosen_backend = backend or settings.TRANSCRIPTION_BACKEND
        logger.info(f"Starting transcription using backend: {chosen_backend} on {audio_file_path}")

        primary_err = None
        # Step 1: Attempt primary backend
        try:
            if chosen_backend == "nvidia" and self.nvidia_api_key:
                return self._transcribe_nvidia(audio_file_path)
            elif chosen_backend == "groq_whisper" and self.groq_api_key:
                return self._transcribe_groq(audio_file_path)
            elif self.nvidia_api_key:
                return self._transcribe_nvidia(audio_file_path)
            elif self.groq_api_key:
                return self._transcribe_groq(audio_file_path)
        except Exception as e:
            primary_err = e
            logger.warning(f"Primary transcription with {chosen_backend} failed: {e}. Switching to automatic fallback...")

        # Step 2: Automatic Fallback
        if self.groq_api_key and chosen_backend != "groq_whisper":
            try:
                logger.info("Executing automatic fallback to Groq Whisper...")
                return self._transcribe_groq(audio_file_path)
            except Exception as fb_err:
                logger.error(f"Fallback Groq Whisper also failed: {fb_err}")
                raise TranscriptionError(f"Both transcription backends failed. Primary: {primary_err} | Fallback: {fb_err}")
        elif self.nvidia_api_key and chosen_backend == "groq_whisper":
            try:
                logger.info("Executing automatic fallback to NVIDIA Omni...")
                return self._transcribe_nvidia(audio_file_path)
            except Exception as fb_err:
                logger.error(f"Fallback NVIDIA Omni also failed: {fb_err}")
                raise TranscriptionError(f"Both transcription backends failed. Primary: {primary_err} | Fallback: {fb_err}")

        raise TranscriptionError(f"Transcription failed: {primary_err}")

    def _transcribe_nvidia(self, file_path: str) -> Tuple[str, str]:
        """Transcribes using NVIDIA Nemotron 3 Nano Omni multimodal model (build.nvidia.com free tier)."""
        url = "https://integrate.api.nvidia.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.nvidia_api_key}",
            "Content-Type": "application/json"
        }

        ext = os.path.splitext(file_path)[1].lower()
        # If file is a raw video container (.mp4, .mov, etc.) and FFmpeg is not installed,
        # NVIDIA NIM cannot decode video containers. Delegate directly to Groq Whisper.
        if ext in [".mp4", ".mov", ".m4v", ".webm", ".avi", ".mkv"] and not shutil.which("ffmpeg"):
            raise ValueError(f"Raw video format {ext} cannot be decoded without FFmpeg.")

        # Ensure audio is 16kHz PCM WAV for guaranteed decoding by NVIDIA NIM
        wav_file = file_path
        cleanup_wav = False
        if not file_path.lower().endswith(".wav"):
            base = os.path.splitext(file_path)[0]
            temp_wav = f"{base}_nv.wav"
            try:
                cmd = ["ffmpeg", "-y", "-i", file_path, "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", temp_wav]
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                if os.path.exists(temp_wav) and os.path.getsize(temp_wav) > 100:
                    wav_file = temp_wav
                    cleanup_wav = True
            except Exception as e:
                logger.warning(f"Could not convert to wav before NVIDIA transcription: {e}")
                # If conversion failed and file is not audio (e.g. mp4), raise to trigger fallback
                if ext in [".mp4", ".mov", ".m4v", ".webm", ".avi", ".mkv"]:
                    raise ValueError(f"Video file {file_path} could not be converted to audio.")

        try:
            with open(wav_file, "rb") as f:
                b64_audio = base64.b64encode(f.read()).decode("utf-8")

            ext = os.path.splitext(wav_file)[1].lower().replace(".", "") or "wav"
            mime_map = {
                "wav": "audio/wav",
                "mp3": "audio/mpeg",
                "mpeg": "audio/mpeg",
                "ogg": "audio/ogg",
                "flac": "audio/flac"
            }
            mime = mime_map.get(ext, "audio/wav")

            payload = {
                "model": settings.NVIDIA_AUDIO_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "audio_url",
                                "audio_url": {"url": f"data:{mime};base64,{b64_audio}"}
                            },
                            {
                                "type": "text",
                                "text": (
                                    "Listen to this audio clip and transcribe the spoken words verbatim. "
                                    "Return ONLY a valid JSON object matching this exact format:\n"
                                    "{\n"
                                    "  \"transcript\": \"spoken text here\",\n"
                                    "  \"language\": \"English\"\n"
                                    "}\n"
                                    "If the audio is completely silent or contains only music without any spoken words, "
                                    "set transcript to an empty string \"\"."
                                )
                            }
                        ]
                    }
                ],
                "max_tokens": 1500,
                "temperature": 0.2
            }

            with httpx.Client(timeout=90.0) as client:
                resp = client.post(url, headers=headers, json=payload)
        finally:
            if cleanup_wav and os.path.exists(wav_file):
                try:
                    os.remove(wav_file)
                except Exception:
                    pass

        if resp.status_code != 200:
            raise TranscriptionError(f"NVIDIA Omni ASR returned {resp.status_code}: {resp.text}")

        res_data = resp.json()
        message = res_data["choices"][0]["message"]
        content = message.get("content") or ""

        # If model put output into reasoning_content
        if not content and message.get("reasoning_content"):
            content = message["reasoning_content"]

        try:
            # Clean up markdown code blocks if any
            clean_content = content.strip()
            if "```json" in clean_content:
                clean_content = clean_content.split("```json")[1].split("```")[0].strip()
            elif "```" in clean_content:
                clean_content = clean_content.split("```")[1].split("```")[0].strip()

            parsed = json.loads(clean_content)
            transcript = parsed.get("transcript", "").strip()
            language = parsed.get("language", "English")
            if not transcript:
                raise TranscriptionError("No spoken speech was detected in this Reel (music or silence only).")
            return transcript, language
        except json.JSONDecodeError:
            # If plain text returned
            if content.strip():
                return content.strip(), "English"
            raise TranscriptionError("Could not extract speech transcript from audio.")

    def _transcribe_groq(self, file_path: str) -> Tuple[str, str]:
        """Fallback: Transcribes using Groq Whisper API with in-memory bytes and retry."""
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.groq_api_key}"}

        filename = os.path.basename(file_path)
        ext = os.path.splitext(file_path)[1].lower()
        mime_map = {
            ".mp3": "audio/mpeg",
            ".m4a": "audio/m4a",
            ".wav": "audio/wav",
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".ogg": "audio/ogg",
        }
        mime_type = mime_map.get(ext, "application/octet-stream")

        with open(file_path, "rb") as f:
            audio_bytes = f.read()

        last_error = ""
        for attempt in range(1, 4):
            for model_name in ["whisper-large-v3-turbo", "whisper-large-v3"]:
                try:
                    files = {"file": (filename, audio_bytes, mime_type)}
                    data = {
                        "model": model_name,
                        "response_format": "verbose_json"
                    }
                    with httpx.Client(timeout=90.0) as client:
                        response = client.post(url, headers=headers, files=files, data=data)

                    if response.status_code == 200:
                        res_json = response.json()
                        transcript = res_json.get("text", "").strip()
                        detected_language = res_json.get("language", "English")
                        if not transcript:
                            raise TranscriptionError("No speech detected in this Reel (music or silence only).")
                        return transcript, detected_language
                    else:
                        last_error = f"{response.status_code}: {response.text}"
                except (httpx.NetworkError, ConnectionResetError, OSError) as net_err:
                    last_error = str(net_err)
                    logger.warning(f"Groq network retry attempt {attempt}: {net_err}")
                    time.sleep(2)

        raise TranscriptionError(f"Groq Whisper transcription failed: {last_error}")

transcriber = AudioTranscriber()
