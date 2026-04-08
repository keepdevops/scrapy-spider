#!/usr/bin/env bash
set -euo pipefail

CONFIG_FILE="${1:-config_sf_startups.yaml}"
OUTPUT_NAME="${2:-results.json}"

PROJECT_DIR="$(pwd)"
DATA_DIR="${PROJECT_DIR}/data"
mkdir -p "${DATA_DIR}"

echo "=== Using config: ${CONFIG_FILE} ==="

docker build -t hiring-scraper:latest .

docker run --rm \
  --name hiring-scraper-run \
  -v "${DATA_DIR}:/data" \
  --ipc=host \
  --memory=4g \
  hiring-scraper:latest \
  scrapy crawl tech_and_startup_careers \
    -a "config_path=${CONFIG_FILE}" \
    -o "/data/${OUTPUT_NAME}"

echo "=== Done! Results in ./data/${OUTPUT_NAME} ==="
ls -la "${DATA_DIR}"
