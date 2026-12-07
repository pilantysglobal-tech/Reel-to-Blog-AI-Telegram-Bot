import unittest
from datetime import datetime
from app.utils.url_parser import extract_instagram_reel_info
from app.database import init_db, get_reel_by_id, create_or_update_reel, get_user_preferences, update_user_preferences

class TestNvidiaPipeline(unittest.TestCase):
    def setUp(self):
        init_db()

    def test_url_parser(self):
        url, reel_id = extract_instagram_reel_info("https://www.instagram.com/reel/De4hninI6oP/?igsh=abc123xyz")
        self.assertEqual(reel_id, "De4hninI6oP")
        self.assertEqual(url, "https://www.instagram.com/reel/De4hninI6oP/")

    def test_database_and_duplicate_detection(self):
        test_id = f"test_{int(datetime.utcnow().timestamp())}"
        test_url = f"https://www.instagram.com/reel/{test_id}/"

        blog_data = {
            "reel_id": test_id,
            "reel_url": test_url,
            "blog_title": "100% Free NVIDIA Blog",
            "keywords": "AI, NVIDIA, Automation",
            "word_count": 550
        }

        # Verify no keyword collision happens
        create_or_update_reel(telegram_user_id=123, status="completed", **blog_data)

        record = get_reel_by_id(test_id)
        self.assertIsNotNone(record)
        self.assertEqual(record["blog_title"], "100% Free NVIDIA Blog")
        self.assertEqual(record["keywords"], "AI, NVIDIA, Automation")

    def test_user_preferences(self):
        update_user_preferences(user_id=8888, preferred_word_count=1500)
        prefs = get_user_preferences(8888)
        self.assertEqual(prefs["preferred_word_count"], 1500)

if __name__ == "__main__":
    unittest.main()
