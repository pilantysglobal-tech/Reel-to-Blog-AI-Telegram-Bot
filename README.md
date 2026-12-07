# Reel-to-Blog AI Telegram Bot (100% Free Tier)

Turn any **Instagram Reel link** or **uploaded video/audio** into an in-depth, SEO-optimized English blog post—complete with title, meta description, keywords, URL slug, and a ready-to-publish `.md` file—delivered directly inside your **Telegram chat**.

Powered by **NVIDIA NIM** free endpoints (`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` for speech transcription + `nvidia/nemotron-3.5-bolt-e4b` for SEO writing) with automatic **Groq Whisper** fallback.

---

## Features

- **Dual Input Support:** Paste an Instagram Reel URL **or** upload/forward a video/audio file directly in Telegram.
- **Automatic Audio Optimization:** Extracts and converts media to clean 16 kHz mono PCM WAV via FFmpeg (`static-ffmpeg` included for cloud environments).
- **Multilingual Speech-to-Text + English Translation:** Transcribes spoken audio in its original language and translates/adapts it into natural, engaging English.
- **Complete SEO Package in Chat:**
  1. **Executive SEO Summary Card** (Blog Title, SEO Title, Meta Description, Keywords, Category, URL Slug, Language, Word Count)
  2. **Full Blog Article** automatically chunked to fit Telegram's message limits
  3. **Downloadable `.md` File** with YAML frontmatter ready for WordPress, Ghost, Medium, Substack, or Notion
- **Zero-Failure Fallback:** Automatically falls back to Groq Whisper if primary audio decoding fails.
- **SQLite Deduplication & Settings:** Remembers processed Reels and lets each user customize target blog word count (`/settings`).
- **Cloud & Docker Ready:** Includes `Dockerfile`, `render.yaml`, and dynamic `$PORT` binding for 24/7 hosting.

---

## How It Works

```text
Instagram Reel Link OR Video Upload (Telegram)
                     │
                     ▼
       Audio Extraction & WAV Conversion (FFmpeg)
                     │
                     ▼
       AI Speech Transcription
       (NVIDIA Nemotron 3 Nano Omni → Groq Whisper fallback)
                     │
                     ▼
       English Translation & SEO Blog Generation
       (NVIDIA Nemotron 3.5 Bolt)
                     │
                     ▼
       Direct Delivery in Telegram Chat:
         1. Executive SEO & Keyword Card
         2. Full Formatted Blog Post
         3. Downloadable .md File with Frontmatter
```

---

## Prerequisites (All Free)

1. **Python 3.10+** (or Docker)
2. **Telegram Bot Token:** Create a bot via [@BotFather](https://t.me/BotFather) on Telegram and copy the token.
3. **NVIDIA NIM API Key (Free):** Sign up at [build.nvidia.com](https://build.nvidia.com) and generate a free API key (`nvapi-...`).
4. **Groq API Key (Optional, Free):** Sign up at [console.groq.com](https://console.groq.com) for automatic Whisper transcription fallback (`gsk_...`).

---

## Quick Start (Local Setup)

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/reel-to-blog-bot.git
cd reel-to-blog-bot
```

### 2. Create a Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your own keys:

```bash
cp .env.example .env
```

Edit `.env`:

```ini
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
NVIDIA_API_KEY=your_nvidia_api_key_here
GROQ_API_KEY=your_groq_api_key_here
```

### 4. Run the Bot

```bash
python run.py
```

*(On Windows, you can also double-click `start_bot.bat` after creating `.venv`.)*

Open your Telegram bot, send `/start`, and paste an Instagram Reel link or upload a video!

---

## Environment Variables Reference

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | **Yes** | `""` | Token from `@BotFather` |
| `NVIDIA_API_KEY` | **Yes** | `""` | Free API key from `build.nvidia.com` |
| `GROQ_API_KEY` | Optional | `""` | Free API key from `console.groq.com` for Whisper fallback |
| `LLM_PROVIDER` | No | `nvidia` | Primary LLM provider (`nvidia` or `groq`) |
| `NVIDIA_LLM_MODEL` | No | `nvidia/nemotron-3.5-bolt-e4b` | NVIDIA model for SEO blog generation |
| `NVIDIA_AUDIO_MODEL` | No | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | NVIDIA omni model for audio transcription |
| `TRANSCRIPTION_BACKEND` | No | `nvidia` | Primary transcription backend (`nvidia` or `groq_whisper`) |
| `FALLBACK_TRANSCRIPTION_BACKEND` | No | `groq_whisper` | Fallback transcription backend |
| `DEFAULT_BLOG_LENGTH` | No | `1000` | Default target word count (`500`, `800`, `1000`, `1500`) |
| `ALLOWED_TELEGRAM_USER_IDS` | No | `""` | Comma-separated Telegram user IDs to restrict access (leave empty for public) |
| `INSTAGRAM_SESSION_ID` | No | `""` | Optional Instagram `sessionid` cookie to bypass login walls on Reel links |

---

## Handling Instagram Login Walls

If Instagram blocks direct link extraction for a Reel, you have two options:

1. **Direct Video Upload (Zero Setup):** Download or screen-record the Reel and send the video file directly to the Telegram bot.
2. **Session Cookie (Optional):** Log into Instagram in your browser, open DevTools (`F12`) → **Application / Storage** → **Cookies** → `https://www.instagram.com`, copy the `sessionid` value, and set `INSTAGRAM_SESSION_ID=...` in `.env` (or your cloud host's environment variables).

---

## Cloud Deployment (24/7 Online)

This repository includes a `Dockerfile` with Python 3.10 and FFmpeg pre-installed.

### Option A: Koyeb (Recommended Free Tier)
1. Fork or push this repo to your GitHub account.
2. Sign in to [koyeb.com](https://www.koyeb.com) and create a new App from your GitHub repo.
3. Select **Dockerfile** as the builder and choose the **Free** instance.
4. Add `TELEGRAM_BOT_TOKEN`, `NVIDIA_API_KEY`, and `GROQ_API_KEY` under Environment Variables.
5. Click **Deploy**.

### Option B: Railway / Hugging Face Spaces / Render
- **Railway:** Connect your GitHub repo, add the environment variables, and deploy.
- **Hugging Face Spaces:** Create a Docker Space, add the variables under **Settings → Variables and secrets**, and push the repo.
- **Render:** Connect the repo (uses `render.yaml` / `Dockerfile`), add your environment variables, and deploy.

---

## Telegram Bot Commands

- `/start` — Welcome message and quick instructions
- `/help` — Usage guide and troubleshooting tips
- `/settings` — Choose your preferred target blog word count (`500`, `800`, `1000`, `1500`)

---

## Project Structure

```text
.
├── app/
│   ├── bot/
│   │   ├── handlers.py          # Telegram message, video, and callback handlers
│   │   └── telegram_client.py   # Async HTTP Telegram Bot API client
│   ├── services/
│   │   ├── llm/
│   │   │   ├── base.py          # Abstract LLM provider interface
│   │   │   ├── factory.py       # Dynamic LLM provider factory
│   │   │   └── nvidia_provider.py # NVIDIA NIM API integration
│   │   ├── blog_generator.py    # English translation & SEO blog generation
│   │   ├── media_extractor.py   # yt-dlp Reel downloader & FFmpeg WAV converter
│   │   └── transcriber.py       # NVIDIA Omni & Groq Whisper transcription
│   ├── utils/
│   │   ├── logger.py            # Application logger
│   │   └── url_parser.py        # Instagram Reel URL parser
│   ├── config.py                # Pydantic settings loader (.env)
│   ├── database.py              # SQLite storage & auto-migration
│   └── main.py                  # FastAPI app & Telegram polling worker
├── data/                        # SQLite database directory (gitignored)
├── temp_media/                  # Temporary audio/video scratch directory (gitignored)
├── .env.example                 # Template environment configuration
├── .dockerignore
├── .gitignore
├── Dockerfile                   # Python 3.10 + FFmpeg container image
├── render.yaml                  # Render blueprint configuration
├── requirements.txt
├── run.py                       # Server entrypoint
├── start_bot.bat                # Windows quick-start script
└── test_pipeline.py             # Unit tests
```

---

## Running Tests

```bash
python test_pipeline.py
```

---

## Security & Privacy

- Never commit your `.env` file, API keys, or `cookies.txt` to version control.
- Both `.gitignore` and `.dockerignore` are pre-configured to exclude `.env`, `cookies.txt`, SQLite databases, and temporary media files.
