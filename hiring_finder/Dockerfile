# Dockerfile for AI/Tech Job Scraper
FROM mcr.microsoft.com/playwright/python:v1.58.0-jammy

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-liberation libasound2 libatk-bridge2.0-0 libatk1.0-0 libcups2 \
    libdbus-1-3 libgbm1 libnspr4 libnss3 libpango-1.0-0 libx11-6 \
    libxcomposite1 libxdamage1 libxext6 libxfixes3 libxrandr2 libxss1 libxtst6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first for caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Set up browser path
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# Install browsers (cached layer)
RUN playwright install --with-deps chromium

# Create user
RUN useradd -m -u 1001 scrapyuser && \
    mkdir -p /app/data /ms-playwright && \
    chown -R scrapyuser:scrapyuser /app /ms-playwright 2>/dev/null || true

USER scrapyuser
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

VOLUME ["/app/data"]

CMD ["python3", "scrape_parallel.py"]
