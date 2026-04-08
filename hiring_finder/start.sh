#!/bin/bash
set -e

CONFIG_FILE=${1:-config_sf_startups.yaml}

echo "=== Building Docker image for hiring scraper ==="
docker build -t hiring-scraper:latest .

echo "=== Running the Playwright scraper with config: $CONFIG_FILE ==="
docker run --rm \
    -v "$(pwd)/data:/app/data" \
    -v "$(pwd)/$CONFIG_FILE:/app/config_sf_startups.yaml" \
    hiring-scraper:latest

echo "=== Finished! Results in ./data/results.yaml ==="
ls -la data/

echo ""
echo "=== First 30 lines of results ==="
head -n 30 data/results.yaml

echo ""
echo "=== Browser UI Available ==="
echo "Run: python3 serve_results.py"
echo "Then open: http://localhost:8080/data/viewer.html"
