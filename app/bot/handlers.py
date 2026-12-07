import os
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime
from app.config import settings
from app.utils.logger import logger
from app.utils.url_parser import extract_instagram_reel_info
from app.database import (
    get_reel_by_id,
    create_or_update_reel,
    get_user_preferences,
    update_user_preferences,
    get_recent_blogs
)
from app.services.media_extractor import media_extractor, MediaBlockedError
from app.services.transcriber import transcriber
from app.services.blog_generator import blog_generator
from app.bot.telegram_client import telegram_client

class BotHandler:
    def __init__(self):
        self.client = telegram_client

    def is_authorized(self, user_id: int) -> bool:
        allowed = settings.allowed_users
        if not allowed:
            return True
        return user_id in allowed

    async def handle_update(self, update: Dict[str, Any]):
        try:
            if "callback_query" in update:
                await self.handle_callback(update["callback_query"])
                return

            if "message" in update:
                message = update["message"]
                user_id = message.get("from", {}).get("id")
                chat_id = message.get("chat", {}).get("id")

                if not chat_id or not user_id:
                    return

                if not self.is_authorized(user_id):
                    await self.client.send_message(chat_id=chat_id, text="⛔ Access Denied.")
                    return

                text = (message.get("text") or message.get("caption") or "").strip()
                if text.startswith("/"):
                    await self.handle_command(chat_id, user_id, text, message)
                    return

                # Direct video/audio file upload
                if any(k in message for k in ["video", "document", "video_note", "audio", "voice"]):
                    await self.handle_video_upload(chat_id, user_id, message)
                    return

                # Reel link in text
                reel_info = extract_instagram_reel_info(text)
                if reel_info:
                    canonical_url, reel_id = reel_info
                    await self.process_reel(chat_id, user_id, canonical_url, reel_id)
                    return

                await self.client.send_message(
                    chat_id=chat_id,
                    text=(
                        "👋 <b>Welcome to Reel-to-Blog AI Generator!</b> (100% Free with NVIDIA NIM)\n\n"
                        "To generate a complete SEO blog post directly in chat:\n"
                        "1. Send or share an <b>Instagram Reel link</b>, OR\n"
                        "2. Upload/forward any <b>video file (.mp4)</b> directly!\n\n"
                        "Type /help for instructions or /settings to change blog length."
                    )
                )
        except Exception as e:
            logger.error(f"Error handling update: {e}", exc_info=True)

    async def handle_command(self, chat_id: int, user_id: int, text: str, message: Dict[str, Any]):
        parts = text.split()
        command = parts[0].lower().split("@")[0]

        if command == "/start":
            prefs = get_user_preferences(user_id)
            welcome = (
                "🚀 <b>Free NVIDIA-Powered Reel-to-Blog AI Generator</b>\n\n"
                "Transform any Reel into an SEO-optimized blog with keywords delivered <b>directly in chat</b>!\n\n"
                f"• Target Length: <b>{prefs['preferred_word_count']} words</b>\n"
                f"• AI Provider: <b>NVIDIA NIM (Free)</b>\n"
                f"• Delivery: <b>In Chat Only</b>\n\n"
                "👉 <b>How to start:</b> Send an Instagram Reel link or upload a video file!"
            )
            await self.client.send_message(chat_id=chat_id, text=welcome)

        elif command == "/help":
            help_text = (
                "📖 <b>Help & Instructions:</b>\n\n"
                "• Send any Reel link or upload a video file directly.\n"
                "• The bot transcribes using NVIDIA/Whisper and writes an SEO article with keywords.\n"
                "• Everything is delivered directly into this chat (no spreadsheets needed!).\n"
                "• Use /settings to change article length (500, 800, 1000, 1500 words)."
            )
            await self.client.send_message(chat_id=chat_id, text=help_text)

        elif command == "/settings":
            await self.send_settings_menu(chat_id, user_id)

        elif command == "/recent":
            recents = get_recent_blogs(limit=5)
            if not recents:
                await self.client.send_message(chat_id=chat_id, text="ℹ️ No blogs have been generated yet.")
                return
            lines = ["📚 <b>Recent Generated Blogs:</b>\n"]
            for r in recents:
                lines.append(f"• <b>{r.get('blog_title', 'Untitled')}</b> ({r.get('word_count', 0)} words)")
            await self.client.send_message(chat_id=chat_id, text="\n".join(lines))

    async def send_settings_menu(self, chat_id: int, user_id: int):
        prefs = get_user_preferences(user_id)
        current_len = prefs["preferred_word_count"]
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": f"{'✅ ' if current_len==500 else ''}500 Words", "callback_data": "set_len_500"},
                    {"text": f"{'✅ ' if current_len==800 else ''}800 Words", "callback_data": "set_len_800"},
                ],
                [
                    {"text": f"{'✅ ' if current_len==1000 else ''}1,000 Words ⭐", "callback_data": "set_len_1000"},
                    {"text": f"{'✅ ' if current_len==1500 else ''}1,500 Words", "callback_data": "set_len_1500"},
                ]
            ]
        }
        await self.client.send_message(
            chat_id=chat_id,
            text=f"⚙️ <b>Configure Target Word Count:</b> (Current: {current_len} words)",
            reply_markup=keyboard
        )

    async def handle_callback(self, callback: Dict[str, Any]):
        callback_id = callback["id"]
        data = callback.get("data", "")
        message = callback.get("message", {})
        chat_id = message.get("chat", {}).get("id")
        user_id = callback.get("from", {}).get("id")

        if not chat_id or not user_id:
            return

        if data.startswith("set_len_"):
            words = int(data.replace("set_len_", ""))
            update_user_preferences(user_id, preferred_word_count=words)
            await self.client.answer_callback_query(callback_id, text=f"Target length set to {words} words!")
            await self.send_settings_menu(chat_id, user_id)

    async def handle_video_upload(self, chat_id: int, user_id: int, message: Dict[str, Any]):
        file_obj = (
            message.get("video")
            or message.get("document")
            or message.get("video_note")
            or message.get("audio")
            or message.get("voice")
        )
        if not file_obj:
            return

        file_id = file_obj.get("file_id")
        file_name = file_obj.get("file_name") or ("voice.ogg" if "voice" in message else "video.mp4")
        ext = os.path.splitext(file_name)[1] or ".mp4"

        reel_id = f"upload_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        status_msg = await self.client.send_message(
            chat_id=chat_id,
            text="📥 <b>Received video file!</b> Downloading for AI processing..."
        )
        msg_id = status_msg.get("result", {}).get("message_id")

        temp_path = None
        try:
            file_bytes = await self.client.download_file_by_id(file_id)
            temp_path = media_extractor.save_uploaded_media(file_bytes, ext, reel_id)
            await self._run_pipeline_on_media(
                chat_id=chat_id,
                user_id=user_id,
                reel_id=reel_id,
                reel_url=f"Direct Upload ({file_name})",
                media_path=temp_path,
                progress_msg_id=msg_id
            )
        except Exception as e:
            logger.error(f"Video upload processing error: {e}", exc_info=True)
            if msg_id:
                await self.client.edit_message_text(
                    chat_id=chat_id,
                    message_id=msg_id,
                    text=self._format_user_error(str(e))
                )
        finally:
            media_extractor.cleanup_file(temp_path)

    def _format_user_error(self, err_text: str) -> str:
        low = err_text.lower()
        if any(k in low for k in ["no audio track", "no_audio_stream", "no speech detected", "silence only"]):
            return (
                "🔇 <b>No Spoken Voice Detected</b>\n\n"
                "This Reel does not contain an audio track or spoken voice (it may be silent or music-only).\n\n"
                "👉 Please send a Reel or video that contains spoken speech/dialogue to generate a blog!"
            )
        return f"❌ <b>Processing Failed:</b> {err_text}"

    async def process_reel(self, chat_id: int, user_id: int, reel_url: str, reel_id: str):
        existing = get_reel_by_id(reel_id)
        if existing and existing.get("status") in ["completed", "Ready for publishing"]:
            await self.client.send_message(
                chat_id=chat_id,
                text=f"⚠️ <b>Reel <code>{reel_id}</code> was already processed!</b>\nDelivering existing blog to chat..."
            )
            await self._deliver_blog_to_chat(chat_id, existing)
            return

        status_msg = await self.client.send_message(
            chat_id=chat_id,
            text=f"📥 <b>Received Reel URL:</b> <code>{reel_id}</code>\nInitializing AI pipeline..."
        )
        msg_id = status_msg.get("result", {}).get("message_id")

        audio_path = None
        try:
            await self.client.edit_message_text(chat_id=chat_id, message_id=msg_id, text="📥 <b>Step 1/3:</b> Extracting audio from Instagram Reel...")
            create_or_update_reel(reel_id, reel_url, user_id, "extracting")

            try:
                audio_path = await asyncio.to_thread(media_extractor.extract_audio_from_reel, reel_url, reel_id)
            except MediaBlockedError:
                await self.client.edit_message_text(
                    chat_id=chat_id,
                    message_id=msg_id,
                    text=(
                        "🔒 <b>Instagram Login Wall Encountered</b>\n\n"
                        "Instagram requires login to access this Reel via link.\n\n"
                        "👉 <b>Fast Solution:</b> Download or screen-record the Reel on your phone "
                        "and <b>send the video file directly into this chat</b>! The bot will process it immediately."
                    )
                )
                create_or_update_reel(reel_id, reel_url, user_id, "blocked_needs_video_upload")
                return

            await self._run_pipeline_on_media(
                chat_id=chat_id,
                user_id=user_id,
                reel_id=reel_id,
                reel_url=reel_url,
                media_path=audio_path,
                progress_msg_id=msg_id
            )
        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            create_or_update_reel(reel_id, reel_url, user_id, "failed", error_message=str(e))
            if msg_id:
                await self.client.edit_message_text(
                    chat_id=chat_id,
                    message_id=msg_id,
                    text=self._format_user_error(str(e))
                )
        finally:
            media_extractor.cleanup_file(audio_path)

    async def _run_pipeline_on_media(
        self,
        chat_id: int,
        user_id: int,
        reel_id: str,
        reel_url: str,
        media_path: str,
        progress_msg_id: int
    ):
        prefs = get_user_preferences(user_id)
        word_count = prefs["preferred_word_count"]

        # Step 2: Convert to clean speech audio & transcribe
        await self.client.edit_message_text(
            chat_id=chat_id,
            message_id=progress_msg_id,
            text="🎙️ <b>Step 2/3:</b> Transcribing speech with AI & detecting language..."
        )

        speech_audio = await asyncio.to_thread(media_extractor.convert_to_speech_audio, media_path)
        try:
            transcript, language = await asyncio.to_thread(transcriber.transcribe, speech_audio)
        finally:
            if speech_audio != media_path:
                media_extractor.cleanup_file(speech_audio)

        # Step 3: Generate SEO Blog
        await self.client.edit_message_text(
            chat_id=chat_id,
            message_id=progress_msg_id,
            text=f"✍️ <b>Step 3/3:</b> Crafting in-depth SEO blog (~{word_count} words)..."
        )

        blog_result = await asyncio.to_thread(
            blog_generator.process_reel_content,
            original_transcript=transcript,
            detected_language=language,
            target_word_count=word_count,
            provider_name="nvidia"
        )

        blog_data = {
            "reel_id": reel_id,
            "reel_url": reel_url,
            "original_language": language,
            "original_transcript": transcript,
            "english_transcript": blog_result.get("english_transcript", ""),
            "blog_title": blog_result.get("blog_title", ""),
            "full_content": blog_result.get("full_blog_content", ""),
            "full_blog_content": blog_result.get("full_blog_content", ""),
            "seo_title": blog_result.get("seo_title", ""),
            "meta_description": blog_result.get("meta_description", ""),
            "keywords": blog_result.get("keywords", ""),
            "category": blog_result.get("category", ""),
            "url_slug": blog_result.get("url_slug", "reel-blog"),
            "word_count": blog_result.get("word_count", word_count),
        }

        # Save record
        create_or_update_reel(telegram_user_id=user_id, status="completed", **blog_data)

        # Notify & Deliver in Chat Only
        await self.client.edit_message_text(
            chat_id=chat_id,
            message_id=progress_msg_id,
            text="🎉 <b>Blog Generated Successfully!</b> Delivering to chat..."
        )

        await self._deliver_blog_to_chat(chat_id, blog_data)

    async def _deliver_blog_to_chat(self, chat_id: int, blog_data: Dict[str, Any]):
        """Delivers the Executive SEO Card with keywords, the full blog, and .md file directly in Telegram chat."""
        slug = blog_data.get("url_slug", "reel-blog")

        # 1. Executive SEO & Keyword Card
        seo_card = (
            "📌 <b>BLOG & SEO SUMMARY (Delivered in Chat)</b>\n\n"
            f"📝 <b>Title:</b> {blog_data.get('blog_title')}\n\n"
            f"🔍 <b>SEO Title:</b> {blog_data.get('seo_title')}\n"
            f"📋 <b>Meta Description:</b> <i>{blog_data.get('meta_description')}</i>\n"
            f"🏷️ <b>Keywords:</b> <code>{blog_data.get('keywords')}</code>\n"
            f"📂 <b>Category:</b> {blog_data.get('category')} | 🔗 <b>Slug:</b> <code>{slug}</code>\n"
            f"🌐 <b>Language:</b> {blog_data.get('original_language')} | 📊 <b>Words:</b> {blog_data.get('word_count')}"
        )
        await self.client.send_message(chat_id=chat_id, text=seo_card)

        # 2. Full Blog Article in chat
        content = blog_data.get("full_blog_content", "")
        if content:
            await self.client.send_chunked_message(chat_id=chat_id, text=content)

        # 3. Downloadable Markdown File Attachment
        md_bytes = (
            f"---\n"
            f"title: \"{blog_data.get('blog_title')}\"\n"
            f"seo_title: \"{blog_data.get('seo_title')}\"\n"
            f"meta_description: \"{blog_data.get('meta_description')}\"\n"
            f"keywords: \"{blog_data.get('keywords')}\"\n"
            f"category: \"{blog_data.get('category')}\"\n"
            f"url_slug: \"{slug}\"\n"
            f"date: \"{datetime.utcnow().strftime('%Y-%m-%d')}\"\n"
            f"---\n\n"
            f"{content}\n"
        ).encode("utf-8")

        await self.client.send_document(
            chat_id=chat_id,
            file_bytes=md_bytes,
            filename=f"{slug}.md",
            caption=f"📄 <b>{slug}.md</b> (Ready to publish to WordPress, Ghost, Medium, or Notion)"
        )

bot_handler = BotHandler()
