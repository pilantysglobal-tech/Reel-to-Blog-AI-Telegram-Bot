import os
import uuid
import shutil
import subprocess
from typing import Optional
import yt_dlp
from app.config import settings
from app.utils.logger import logger

class MediaExtractionError(Exception):
    pass

class MediaBlockedError(MediaExtractionError):
    pass

class MediaExtractor:
    def __init__(self, temp_dir: Optional[str] = None):
        self.temp_dir = temp_dir or settings.MEDIA_TEMP_DIR
        os.makedirs(self.temp_dir, exist_ok=True)

    def extract_audio_from_reel(self, reel_url: str, reel_id: str) -> str:
        """Downloads audio from Instagram Reel using yt-dlp."""
        output_template = os.path.join(self.temp_dir, f"{reel_id}_{uuid.uuid4().hex[:6]}.%(ext)s")

        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio/best[acodec!=none]/best',
            'outtmpl': output_template,
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': False,
            'socket_timeout': 20,
            'noplaylist': True,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                'Accept-Language': 'en-US,en;q=0.9',
            }
        }

        # Check for session ID, cookies file, or browser cookies
        if settings.INSTAGRAM_SESSION_ID:
            try:
                with open(settings.INSTAGRAM_COOKIES_FILE, "w", encoding="utf-8") as f:
                    f.write(
                        "# Netscape HTTP Cookie File\n"
                        f".instagram.com\tTRUE\t/\tTRUE\t2147483647\tsessionid\t{settings.INSTAGRAM_SESSION_ID.strip()}\n"
                    )
                logger.info(f"Generated {settings.INSTAGRAM_COOKIES_FILE} from INSTAGRAM_SESSION_ID.")
            except Exception as e:
                logger.warning(f"Could not write cookies file: {e}")

        if os.path.exists(settings.INSTAGRAM_COOKIES_FILE):
            ydl_opts['cookiefile'] = settings.INSTAGRAM_COOKIES_FILE
        elif settings.COOKIES_FROM_BROWSER:
            ydl_opts['cookiesfrombrowser'] = (settings.COOKIES_FROM_BROWSER,)

        logger.info(f"Attempting to download audio from Reel: {reel_url}")
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(reel_url, download=True)
                if not info:
                    raise MediaBlockedError("Could not extract media info from Reel URL.")

                filename = ydl.prepare_filename(info)
                if not os.path.exists(filename):
                    base, _ = os.path.splitext(filename)
                    for ext in [".m4a", ".mp3", ".webm", ".mp4", ".wav", ".aac"]:
                        candidate = base + ext
                        if os.path.exists(candidate):
                            filename = candidate
                            break

                if not os.path.exists(filename):
                    raise MediaBlockedError("Downloaded file could not be located on disk.")

                logger.info(f"Audio extracted successfully: {filename}")
                return filename

        except yt_dlp.utils.DownloadError as e:
            err_msg = str(e).lower()
            logger.warning(f"yt-dlp download failed for {reel_url}: {e}")
            if any(term in err_msg for term in ["login", "private", "block", "restricted", "rate-limit", "unsupported", "redirect"]):
                raise MediaBlockedError(
                    "Instagram has restricted direct URL downloading for this Reel. "
                    "Please download or screen-record the Reel and upload the video file directly to the bot!"
                )
            raise MediaExtractionError(f"Failed to extract media: {e}")
        except Exception as e:
            logger.error(f"Unexpected error in media extraction: {e}")
            raise MediaBlockedError("Unable to fetch video directly. Please upload the video file to the bot.")

    def save_uploaded_media(self, file_bytes: bytes, file_ext: str, reel_id: str) -> str:
        """Saves a video/audio file received directly from a Telegram message."""
        filename = f"{reel_id}_{uuid.uuid4().hex[:6]}.{file_ext.lstrip('.')}"
        file_path = os.path.join(self.temp_dir, filename)
        with open(file_path, "wb") as f:
            f.write(file_bytes)
        logger.info(f"Saved uploaded media file: {file_path}")
        return file_path

    def convert_to_speech_audio(self, input_path: str) -> str:
        """
        Converts any video or audio file to a clean 16kHz 16-bit mono PCM WAV via FFmpeg.
        PCM WAV is universally supported by speech AI decoders without lossy codec issues.
        """
        base, _ = os.path.splitext(input_path)
        output_path = f"{base}_clean.wav"
        try:
            cmd = [
                "ffmpeg", "-y", "-i", input_path,
                "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
                output_path
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                logger.info(f"FFmpeg converted {input_path} to clean speech WAV: {output_path}")
                return output_path
        except Exception as e:
            logger.warning(f"FFmpeg audio conversion note: {e}. Using raw file.")
        return input_path

    @staticmethod
    def cleanup_file(file_path: Optional[str]):
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Cleaned up temporary file: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to remove temporary file {file_path}: {e}")

media_extractor = MediaExtractor()
