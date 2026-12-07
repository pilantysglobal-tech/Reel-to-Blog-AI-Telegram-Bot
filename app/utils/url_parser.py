import re
from typing import Optional, Tuple

INSTAGRAM_REEL_REGEX = re.compile(
    r'(?:https?:\/\/)?(?:www\.)?(?:instagram\.com|instagr\.am)\/(?:reel|reels|p|tv|share\/reel)\/([A-Za-z0-9_\-]+)',
    re.IGNORECASE
)

def extract_instagram_reel_info(text: str) -> Optional[Tuple[str, str]]:
    """Extracts canonical Instagram Reel URL and unique Reel ID."""
    if not text:
        return None
    match = INSTAGRAM_REEL_REGEX.search(text)
    if not match:
        return None
    reel_id = match.group(1)
    canonical_url = f"https://www.instagram.com/reel/{reel_id}/"
    return canonical_url, reel_id

def is_instagram_url(text: str) -> bool:
    return extract_instagram_reel_info(text) is not None
