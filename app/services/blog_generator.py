import json
import re
from typing import Dict, Any, Optional
from app.services.llm.factory import get_llm_provider
from app.utils.logger import logger

class BlogGenerator:
    def __init__(self, provider_name: Optional[str] = None):
        self.provider_name = provider_name

    def process_reel_content(
        self,
        original_transcript: str,
        detected_language: str,
        target_word_count: int = 1000,
        provider_name: Optional[str] = None
    ) -> Dict[str, Any]:
        llm = get_llm_provider(provider_name or self.provider_name)

        # 1. Translate / Polish
        english_transcript = self._translate_transcript(llm, original_transcript, detected_language)

        # 2. Craft SEO Blog Post
        blog_data = self._generate_seo_blog(llm, english_transcript, target_word_count)
        blog_data["english_transcript"] = english_transcript
        return blog_data

    def _translate_transcript(self, llm, transcript: str, language: str) -> str:
        is_english = language.lower() in ["en", "english"]
        if is_english:
            prompt = (
                f"Below is a spoken audio transcript from a Reel:\n\n\"{transcript}\"\n\n"
                "Clean up spoken filler words (um, uh, like) while keeping 100% of the speaker's ideas, tone, and technical details. "
                "Output ONLY the cleaned transcript text."
            )
        else:
            prompt = (
                f"Below is a spoken transcript originally in {language}:\n\n\"{transcript}\"\n\n"
                "Translate this into natural, clear English preserving every nuance, technical term, and key point. "
                "Output ONLY the translated English transcript text."
            )

        system = "You are an expert bilingual transcriber and translator. Provide clear, accurate English."
        return llm.generate(prompt=prompt, system_prompt=system, temperature=0.3).strip()

    def _generate_seo_blog(self, llm, english_transcript: str, target_word_count: int) -> Dict[str, Any]:
        logger.info(f"Generating SEO blog (~{target_word_count} words)...")

        system = (
            "You are a premier tech copywriter, SEO strategist, and authoritative blogger. "
            "You turn short-form video transcripts into comprehensive, highly engaging, long-form articles."
        )

        prompt = f"""
Transform this spoken Reel transcript into an exceptional, comprehensive blog post.

TRANSCRIPT:
"{english_transcript}"

SPECIFICATIONS:
1. Target Word Count: Approximately {target_word_count} words.
2. Blog Content Structure (Markdown):
   - Catchy, click-worthy H1 Title
   - Introduction: Engaging hook, problem statement, and what the reader will learn.
   - Core Concepts (H2 and H3 Headings): In-depth breakdown with clear explanations.
   - Practical Walkthrough / Real-World Examples: Step-by-step guidance.
   - Key Takeaways & Actionable Advice: Bulleted list.
   - Conclusion & Call to Action (CTA).
3. SEO Specifications:
   - SEO Title: High-CTR, strictly under 60 characters.
   - Meta Description: Compelling summary, strictly under 160 characters.
   - Keywords: 6-10 targeted SEO keywords (comma-separated).
   - Category: Relevant niche category (e.g. AI & Automation, Productivity, Tech Guide).
   - URL Slug: Clean, lowercase hyphenated slug.

OUTPUT FORMAT:
Return ONLY a valid JSON object matching this schema:
{{
  "blog_title": "Catchy H1 Title",
  "seo_title": "SEO Optimized Title (<60 chars)",
  "meta_description": "Search snippet (<160 chars)",
  "keywords": "keyword 1, keyword 2, keyword 3, keyword 4, keyword 5",
  "category": "Technology & AI",
  "url_slug": "example-url-slug",
  "full_blog_content": "# Blog Title\\n\\nComplete article markdown here..."
}}
"""

        raw = llm.generate(prompt=prompt, system_prompt=system, json_mode=True, temperature=0.6)
        return self._clean_json(raw, target_word_count)

    def _clean_json(self, raw_text: str, target_word_count: int) -> Dict[str, Any]:
        cleaned = raw_text.strip()
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1].split("```")[0].strip()
        elif "```" in cleaned:
            cleaned = cleaned.split("```")[1].split("```")[0].strip()

        try:
            data = json.loads(cleaned)
            content = data.get("full_blog_content", "")
            data["word_count"] = len(content.split())
            return data
        except Exception:
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group(0))
                    content = data.get("full_blog_content", "")
                    data["word_count"] = len(content.split())
                    return data
                except Exception:
                    pass

            return {
                "blog_title": "AI Generated Blog from Reel",
                "seo_title": "AI Blog: Insights & Practical Guide",
                "meta_description": "Explore practical insights, tips, and step-by-step strategies.",
                "keywords": "AI, Productivity, Automation, Tech Guide",
                "category": "Technology",
                "url_slug": "ai-blog-from-reel",
                "full_blog_content": raw_text,
                "word_count": len(raw_text.split())
            }

blog_generator = BlogGenerator()
