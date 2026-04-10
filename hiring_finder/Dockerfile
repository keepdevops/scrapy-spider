FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN python3 -m playwright install chromium

# Copy application code
COPY . .

EXPOSE 8765

# Use bash explicitly so bind-mounts (.:/app) do not require +x on the host file.
ENTRYPOINT ["/bin/bash", "/app/docker-entrypoint.sh"]
