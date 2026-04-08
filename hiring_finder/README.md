# AI/Tech Job Scraper

A high-performance job scraper for AI and tech companies, featuring Greenhouse API integration, parallel scraping, and a browser-based results viewer.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Features

- **Multi-Source Scraping**: Greenhouse API, Lever API, direct HTML scraping
- **74+ Companies**: AI labs, tech giants, defense contractors, startups
- **Parallel Processing**: Async scraping with Playwright
- **Smart Filtering**: AI/ML keywords, location, experience level
- **Browser UI**: Dark-themed results viewer with search/export
- **Docker Ready**: One-command deployment

## Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone and run
git clone https://github.com/your-username/hiring_finder.git
cd hiring_finder

# Build image
docker build -t hiring-scraper .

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

## Companies Covered

### AI Labs
- Anthropic, OpenAI, xAI, Scale AI, Together AI
- Mistral AI, Cohere, Stability AI, Inflection
- Adept, Character.AI, Runway, Cerebras, Groq

### Tech Giants
- NVIDIA, Databricks, MongoDB, Cloudflare, Elastic
- Datadog, Okta, Zscaler, Figma, Vercel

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
  companies_scraped: 74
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

## Docker Compose Profiles

```bash
docker compose --profile run up        # Just scraper
docker compose --profile viewer up     # Just viewer
docker compose --profile full up       # Both scraper + viewer
```

## Project Structure

```
hiring_finder/
├── scrape_parallel.py      # Main scraper
├── serve_results.py       # HTTP server for viewer
├── Dockerfile             # Docker image
├── docker-compose.yml     # Docker Compose
├── requirements.txt      # Python dependencies
├── data/
│   ├── results.yaml       # Output (YAML)
│   ├── results.json       # Output (JSON)
│   └── viewer.html       # Browser UI
└── README.md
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

## Configuration

Edit `scrape_parallel.py` to add/remove companies:

```python
DEFAULT_COMPANIES = {
    "Company Name": "https://careers.company.com",
    ...
}

GREENHOUSE_APIS = {
    "company_key": "https://boards-api.greenhouse.io/v1/boards/company/jobs",
    ...
}
```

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

## Contributing

1. Fork the repository
2. Add companies to `DEFAULT_COMPANIES` and `GREENHOUSE_APIS`
3. Test with `python3 scrape_parallel.py --companies "Company Name"`
4. Submit a PR

## License

MIT License - feel free to use and modify.

## Acknowledgments

- [Greenhouse API](https://developers.greenhouse.io/) - Job board API
- [Playwright](https://playwright.dev/) - Browser automation
- [js-yaml](https://cdnjs.com/libraries/js-yaml) - YAML parsing in browser
