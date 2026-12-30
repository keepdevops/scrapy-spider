# scrapy-spider

Python tooling that scrapes AI and tech career pages (and common job-board APIs), filters listings, and writes YAML/JSON results you can browse locally.

**Part of [Cofiswarm](https://keepdevops.github.io/cofiswarm-desktop/).** Author: Bret Kuhne, Coficube LLC.

## What it does

The usable project lives under `hiring_finder/`. The main entry point is `scrape_parallel.py`:

- Tries public **Greenhouse**, **Ashby**, then **Lever** board APIs for known company keys.
- Falls back to **Playwright** (Chromium) HTML scraping, then plain **requests**, when APIs return nothing.
- Filters jobs by location keywords (default Remote / Bay Area), remote-only mode, and AI/ML-ish title patterns; can exclude interns.
- Writes `data/results.yaml` and a matching `.json` (also keeps `data/previous_results.json` for diffs).
- Ships a static `data/viewer.html` UI served by `serve_results.py`.
- Optional SMTP alerts via `notify.py`, SQLite save/apply tracking via `job_tracker.py`, and a cron helper `schedule.sh`.

A hard-coded list of about 44 default companies is scraped unless you pass `--companies`. Separate Greenhouse/Lever/Ashby URL maps cover many more board slugs than that default list.

## How it fits in Cofiswarm

This repository is Python job-scraping tooling under the Cofiswarm umbrella ([Cofiswarm desktop](https://keepdevops.github.io/cofiswarm-desktop/)). It is **not** a Go module; unlike the self-supporting Cofiswarm Go packages, it stands alone as a Scrapy/Playwright-era experiment with a Playwright + API scraper as the path that actually runs today.

## Requirements

- Python 3.10+ (verified with 3.12)
- Pip packages from `hiring_finder/requirements.txt`: `playwright`, `beautifulsoup4`, `pyyaml`, `requests`, `tqdm`
- Playwright Chromium browser (`python3 -m playwright install chromium`)
- Optional: Docker / Compose files exist under `hiring_finder/` but were not exercised in the environment used to write this README
- Optional: SMTP credentials in `email_config.yaml` for `notify.py` (see `email_config.example.yaml`)

## Install / build

```bash
cd hiring_finder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m playwright install chromium
```

## Usage

Commands below were run successfully against this tree (from `hiring_finder/` with the venv active).

### Help and API dry-run

```bash
python3 scrape_parallel.py --help
python3 scrape_parallel.py --companies Anthropic Databricks Cloudflare --dry-run
```

Dry-run hits the Greenhouse (etc.) APIs only for up to five of the selected companies and prints per-company API name and raw job counts. It does not write result files.

### Scrape a company and write results

```bash
python3 scrape_parallel.py --companies Anthropic -o data/results_readme_test.yaml
```

Example outcome from that run: Greenhouse returned a large Anthropic board dump; after dedupe/filter the run reported hundreds of unique jobs and a small filtered set written to the chosen YAML/JSON paths.

Other useful flags (from `--help`): `--remote-only`, `--include-interns`, `--location` / `-l`, `--min-level`, `--incremental`, `--watch` / `--interval`, `--search` / `-s`.

### Results viewer

```bash
python3 serve_results.py --port 8765
# then open http://localhost:8765/data/viewer.html
```

Verified: `GET /data/viewer.html` and `GET /data/results.yaml` returned HTTP 200.

### Job tracker and notifications

```bash
python3 job_tracker.py status
python3 notify.py --results data/results.yaml
```

`job_tracker.py status` creates/opens `~/.hiring_finder/jobs.db` and prints saved/applied/archived counts. `notify.py` without `email_config.yaml` still loads results, diffs against `previous_results.json`, and exits cleanly when there is nothing new or no recipient configured.

### Older request-only scraper

```bash
python3 scrape_jobs.py
```

Uses `config_sf_startups.yaml` plus a few hard-coded careers URLs, plain `requests` + BeautifulSoup, and overwrites `data/results.yaml` in the older schema (`job_title` / `job_url`). Many sites return 403/404; treat this as a secondary path.

## Configuration

| File | Role |
|------|------|
| `hiring_finder/scrape_parallel.py` | Default companies, API board maps, filters, CLI |
| `hiring_finder/config_sf_startups.yaml` | Company list for `scrape_jobs.py`, Playwright-oriented scripts, and the Scrapy spider |
| `hiring_finder/email_config.example.yaml` | Template for SMTP settings; copy to `email_config.yaml` (gitignored) |
| `hiring_finder/hiring_finder/settings.py` | Scrapy settings (Playwright download handlers referenced) |
| `hiring_finder/Dockerfile` / `docker-compose.yml` | Image entrypoint runs `scrape_jobs_playwright.py`; Compose profiles `run`, `interactive`, `viewer`, `full`, `schedule` |
| `hiring_finder/.github/workflows/scrape.yml` | Scheduled/manual GitHub Action that runs `scrape_parallel.py --remote-only` |

Environment: `EMAIL_CONFIG` can point `notify.py` at a non-default config path. Compose schedule profile bind-mounts `email_config.yaml`.

## Status / limitations

Honest state of the tree as of this README rewrite:

- **Primary path that works:** `scrape_parallel.py` (API + Playwright fallback). Verified dry-run and a live Anthropic scrape.
- **Docker default is a different script:** `docker-entrypoint.sh` runs `scrape_jobs_playwright.py`, not `scrape_parallel.py`. Docker was not available here, so image build/run was not verified.
- **Root `start.sh` is broken:** it runs `scrapy crawl tech_and_startup_careers`, but the only spider is named `hiring_companies`, and **Scrapy is not in `requirements.txt`**.
- **Scrapy package is incomplete:** `hiring_finder/spiders/hiring_spider.py` calls `re.compile` without importing `re`; settings import `scrapy_playwright` handlers that are not declared as dependencies. `SalaryItem` in `items.py` is unused.
- **Broken without extra deps:** `scrape_jobs_stealth.py` and `scrape_interactive.py` import `playwright_stealth`, which is not listed in `requirements.txt` (`ModuleNotFoundError` on import).
- **`--search` schema mismatch:** search expects `scrape_parallel` job fields (`title`, `url`, `description`). Checked-in sample `data/results.yaml` uses the older Playwright schema (`job_title`, `job_url`), so `--search` against that file finds nothing.
- **`WORKDAY_APIS` is unused** in `try_all_apis` (Greenhouse / Ashby / Lever only).
- **Nested `hiring_finder/README.md` previously overstated** features and claimed MIT; this root README is the source of truth.
- **No committed secrets found** (only placeholder SMTP fields in the example email config).

## License

Apache License 2.0. See [LICENSE](LICENSE). Copyright 2026 Bret Kuhne, Coficube LLC.
