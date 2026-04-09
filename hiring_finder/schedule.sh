#!/bin/bash
# Scheduled job scraper - run via cron or systemd timer
# 
# Cron example (run daily at 8am):
# 0 8 * * * cd /path/to/hiring_finder && ./schedule.sh
#
# Or use Docker:
# docker compose --profile schedule up -d

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

LOG_FILE="logs/scraper_$(date +%Y%m%d_%H%M%S).log"
mkdir -p logs

echo "=== Job Scraper Started: $(date) ===" | tee -a "$LOG_FILE"

# Run scraper with default filters
python3 scrape_parallel.py --remote-only 2>&1 | tee -a "$LOG_FILE"

# Send email notification
if [ -f "email_config.yaml" ]; then
    echo "Sending notifications..." | tee -a "$LOG_FILE"
    python3 notify.py 2>&1 | tee -a "$LOG_FILE"
fi

echo "=== Job Scraper Finished: $(date) ===" | tee -a "$LOG_FILE"

# Keep only last 7 days of logs
find logs -name "scraper_*.log" -mtime +7 -delete

echo "Done! Results saved to data/results.yaml"
