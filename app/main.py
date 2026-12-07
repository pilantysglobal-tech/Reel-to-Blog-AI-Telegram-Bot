import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config import settings
from app.utils.logger import logger
from app.database import init_db
from app.bot.telegram_client import telegram_client
from app.bot.handlers import bot_handler

polling_task = None

async def telegram_polling_loop():
    logger.info("Starting Telegram Bot Long Polling worker...")
    offset = 0
    while True:
        try:
            updates = await telegram_client.get_updates(offset=offset, timeout=20)
            for update in updates:
                offset = update["update_id"] + 1
                asyncio.create_task(bot_handler.handle_update(update))
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Polling loop notice: {e}. Retrying in 2s...")
            await asyncio.sleep(2)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing system...")
    try:
        import static_ffmpeg
        static_ffmpeg.add_paths()
        logger.info("static_ffmpeg initialized and added to system PATH.")
    except Exception as e:
        logger.warning(f"static_ffmpeg initialization notice: {e}")

    init_db()

    global polling_task
    if telegram_client.is_configured():
        polling_task = asyncio.create_task(telegram_polling_loop())
        logger.info("Telegram Polling Worker is active.")
    else:
        logger.warning("TELEGRAM_BOT_TOKEN is not configured yet in .env.")

    yield

    if polling_task:
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            pass

app = FastAPI(
    title="NVIDIA AI Reel-to-Blog Generator",
    description="Automated 100% Free Reel-to-Blog generator delivering full SEO blogs and keywords in chat",
    version="2.0.0",
    lifespan=lifespan
)

@app.get("/")
async def root():
    return {
        "service": "NVIDIA AI Reel-to-Blog Generator",
        "status": "online",
        "provider": "NVIDIA NIM (Free Endpoint)",
        "delivery": "chat_only",
        "bot_configured": telegram_client.is_configured()
    }
