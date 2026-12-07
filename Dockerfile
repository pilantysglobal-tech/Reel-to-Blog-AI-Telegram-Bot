# Use lightweight official Python 3.10 image
FROM python:3.10-slim

# Prevent Python from buffering stdout/stderr (essential for real-time cloud logs)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Install system dependencies: FFmpeg is required for audio extraction
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy dependency definition and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project code
COPY . .

# Ensure data and temp directories exist
RUN mkdir -p data temp_media

# Expose default port (Render will override via $PORT)
EXPOSE 8000 10000

# Start bot server (reads $PORT dynamically from Render/Cloud environment)
CMD ["python", "run.py"]
