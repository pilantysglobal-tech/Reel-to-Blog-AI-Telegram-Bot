import os
import argparse
import uvicorn
from app.config import settings
from app.utils.logger import logger

def main():
    default_port = int(os.environ.get("PORT", settings.PORT))
    default_host = os.environ.get("HOST", settings.HOST)

    parser = argparse.ArgumentParser(description="NVIDIA Reel-to-Blog Telegram Automation")
    parser.add_argument("--host", default=default_host, help="Host address")
    parser.add_argument("--port", type=int, default=default_port, help="Port")
    args = parser.parse_args()

    logger.info(f"Starting bot server on http://{args.host}:{args.port}")
    uvicorn.run("app.main:app", host=args.host, port=args.port)

if __name__ == "__main__":
    main()
