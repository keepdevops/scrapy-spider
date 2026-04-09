# AI/Tech Job Scraper

A high-performance job scraper for AI and tech companies, featuring Greenhouse API integration, parallel scraping, browser-based results viewer, email notifications, and scheduled automation.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
[![Scrape Jobs](https://github.com/your-username/hiring_finder/actions/workflows/scrape.yml/badge.svg)](https://github.com/your-username/hiring_finder/actions)

## Features

- **Multi-Source Scraping**: Greenhouse API, Lever API, direct HTML scraping
- **80+ Companies**: AI labs, tech giants, defense contractors, startups
- **Parallel Processing**: Async scraping with Playwright
- **Smart Filtering**: AI/ML keywords, location, seniority level, role tags
- **Browser UI**: Dark-themed results viewer with search/export
- **Email Notifications**: Get alerts when new jobs are found
- **Scheduled Runs**: Daily automated scraping via cron/Docker
- **Docker Ready**: One-command deployment

## Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone and run
git clone https://github.com/your-username/hiring_finder.git
cd hiring_finder

# Build image
docker build -t hiring-scraper:latest .

# Run scraper
docker run --rm -v "$(pwd)/data:/app/data" hiring-scraper

# Or use docker-compose
docker compose --profile full up
```

### Option 2: Local Python

```bash
# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Run scraper
python3 scrape_parallel.py
```

## Usage

### Basic Usage

```bash
# Default: Remote + Bay Area jobs, exclude interns
python3 scrape_parallel.py
```

### Filter Options

```bash
# Remote-only jobs
python3 scrape_parallel.py --remote-only

# Filter by location
python3 scrape_parallel.py -l "San Francisco" "New York" "Seattle"

# Include internships
python3 scrape_parallel.py --include-interns

# Specific companies
python3 scrape_parallel.py --companies Anthropic Scale AI Databricks

# Custom output
python3 scrape_parallel.py -o results_custom.yaml
```

### Browser Viewer

```bash
# Start the viewer server
python3 serve_results.py --port 8765

# Open in browser
open http://localhost:8765/data/viewer.html
```

Or open `data/viewer.html` directly in your browser after running the scraper.

## Docker Compose Profiles

```bash
docker compose --profile run up        # Just scraper
docker compose --profile viewer up    # Just viewer
docker compose --profile full up      # Both scraper + viewer
docker compose --profile schedule up   # Scheduled daily run
```

## Scheduled Scraping

### Option 1: Docker (Recommended)

```bash
# Set up email config
cp email_config.example.yaml email_config.yaml
# Edit email_config.yaml with your SMTP settings

# Start scheduled scraper
docker compose --profile schedule up -d
```

### Option 2: Cron

```bash
# Add to crontab
crontab -e

# Run daily at 8am
0 8 * * * cd /path/to/hiring_finder && ./schedule.sh
```

## Email Notifications

Configure email notifications to get alerted when new jobs are found:

1. Copy the example config:
   ```bash
   cp email_config.example.yaml email_config.yaml
   ```

2. Edit with your SMTP settings (Gmail requires App Password):
   ```yaml
   smtp_host: smtp.gmail.com
   smtp_port: 587
   smtp_user: your-email@gmail.com
   smtp_password: your-app-password
   to_email: recipient@example.com
   ```

3. Run notifications:
   ```bash
   python3 notify.py
   ```

## Companies Covered

### AI Labs
- Anthropic, OpenAI, xAI, Scale AI, Together AI
- Mistral AI, Cohere, Stability AI, Inflection
- Adept, Character.AI, Runway, Cerebras, Groq

### Tech Giants
- NVIDIA, Databricks, MongoDB, Cloudflare, Elastic
- Datadog, Okta, Zscaler, Figma, Vercel
- Airbnb, GitLab, Lyft, Pinterest, Dropbox

### Defense & Aerospace
- Anduril, SpaceX, Rocket Lab, Mercury
- Pure Storage, Rubrik, Dragos, Tanium

### Startups
- Stripe, Brex, Intercom, Braze, Twilio
- Plaid, Toast, Klaviyo, Asana, Airtable

## Output

Results saved to `data/results.yaml` and `data/results.json`:

```yaml
summary:
  total_jobs: 11546
  total_filtered: 103
  companies_scraped: 80
  companies_with_jobs: 54
  generated_at: "2026-04-08 15:30"
  filters:
    location: ["Remote", "Bay Area"]
    remote_only: false
    include_interns: false
    ai_ml_keywords: "ai engineer|ml|machine learning|..."
companies:
  Anthropic:
    count: 423
    ai_ml_count: 50
    jobs:
      - title: Applied AI Engineer
        location: Bay Area / Remote
        url: https://...
        description: "..."
        source: greenhouse_api
```

## GitHub Actions

The scraper can run automatically via GitHub Actions:

1. Fork this repository
2. Add Secrets to your repo (Settings → Secrets):
   - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `TO_EMAIL`
3. The workflow runs daily at 2 PM UTC

## Project Structure

```
hiring_finder/
├── scrape_parallel.py      # Main scraper
├── serve_results.py         # HTTP server for viewer
├── notify.py               # Email notifications
├── schedule.sh             # Scheduled runner script
├── Dockerfile              # Docker image
├── docker-compose.yml      # Docker Compose
├── requirements.txt       # Python dependencies
├── email_config.example.yaml  # Email config template
├── .github/
│   └── workflows/
│       └── scrape.yml     # GitHub Actions
├── data/
│   ├── results.yaml        # Output (YAML)
│   ├── results.json       # Output (JSON)
│   └── viewer.html        # Browser UI
├── .gitignore
├── README.md
└── LICENSE
```

## Browser UI Features

- **Dark theme** results viewer
- **Stats dashboard** - Total, filtered, by company
- **Search** - Filter by title, description, company
- **Quick tags** - AI Engineer, ML Engineer, Data Scientist, etc.
- **Export** - Download as CSV or JSON
- **Responsive** - Works on mobile

## API Fallbacks

The scraper tries multiple sources in order:

1. **Greenhouse API** - Primary source for most companies
2. **Lever API** - For companies using Lever
3. **Ashby API** - For companies using Ashby
4. **Direct HTML** - Playwright scraping
5. **Requests fallback** - Simple HTTP requests

## Troubleshooting

### Playwright fails with bot detection
Many sites block headless browsers. The scraper falls back to API sources.

### No jobs found
Check if the company uses Greenhouse, Lever, or Ashby. Run:
```bash
curl "https://boards-api.greenhouse.io/v1/boards/COMPANY/jobs"
```

### Docker build fails
Ensure you have Docker Desktop installed and running.

### Email not sending
- For Gmail: Use an [App Password](https://support.google.com/accounts/answer/185833)
- Check SMTP settings in email_config.yaml

## Contributing

1. Fork the repository
2. Add companies to `DEFAULT_COMPANIES` and `GREENHOUSE_APIS`
3. Test with `python3 scrape_parallel.py --companies "Company Name"`
4. Submit a PR

## License

MIT License - feel free to use and modify.
