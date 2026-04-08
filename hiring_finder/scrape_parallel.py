import asyncio
import random
import re
import os
import sys
import argparse
import yaml
import json
from collections import defaultdict
from datetime import datetime
from urllib.parse import urljoin

from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import requests

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

DEFAULT_COMPANIES = {
    "Sierra": "https://sierra.ai/careers",
    "Anthropic": "https://www.anthropic.com/careers",
    "Perplexity AI": "https://www.perplexity.ai/hub/careers",
    "Scale AI": "https://scale.com/careers",
    "Databricks": "https://www.databricks.com/company/careers",
    "Together AI": "https://www.together.ai/careers",
    "OpenAI": "https://openai.com/careers/",
    "Anduril": "https://www.anduril.com/careers",
    "NVIDIA": "https://www.nvidia.com/en-us/about-nvidia/careers/",
    "xAI": "https://x.ai/careers",
    "Adept": "https://www.adept.ai/careers",
    "Character.AI": "https://character.ai/careers",
    "Runway": "https://runwayml.com/careers",
    "Cohere": "https://cohere.com/careers",
    "Mistral AI": "https://mistral.ai/careers",
    "ElevenLabs": "https://elevenlabs.io/careers",
    "Cerebras": "https://www.cerebras.net/careers",
    "Groq": "https://groq.com/careers",
    "Replicate": "https://replicate.com/careers",
    "Magic": "https://magic.dev/careers",
    "Symbolic AI": "https://symbolic.ai/careers",
    "Hugging Face": "https://huggingface.co/jobs",
    "Stability AI": "https://stability.ai/careers",
    "Inflection": "https://inflection.ai/careers",
    "Figma": "https://figma.com/careers",
    "Abacus AI": "https://abacus.ai/careers",
    "Weave": "https://weave.io/careers",
    "Nexus": "https://nexus.io/careers",
    "Palo Alto Networks": "https://paloaltonetworks.com/careers",
    "Cribl": "https://cribl.io/careers",
    "Clarifai": "https://clarifai.com/careers",
    "Snorkel": "https://snorkel.ai/careers",
    "SuperAnnotate": "https://superannotate.com/careers",
    "Cloudflare": "https://cloudflare.com/careers",
    "MongoDB": "https://mongodb.com/careers",
    "Datadog": "https://datadog.com/careers",
    "Elastic": "https://elastic.co/careers",
    "Vercel": "https://vercel.com/careers",
    "Fastly": "https://fastly.com/careers",
    "Okta": "https://okta.com/careers",
    "Zscaler": "https://zscaler.com/careers",
    "Lightricks": "https://lightricks.com/careers",
    "Typeface": "https://typeface.ai/careers",
    "ClickHouse": "https://clickhouse.com/careers",
    "PlanetScale": "https://planetscale.com/careers",
    "New Relic": "https://newrelic.com/careers",
    "Sumo Logic": "https://sumologic.com/careers",
    "Fivetran": "https://fivetran.com/careers",
    "Yugabyte": "https://yugabyte.com/careers",
    "Materialize": "https://materialize.com/careers",
    "Outrider": "https://outrider.com/careers",
    "Comet": "https://comet.com/careers",
    "Dataiku": "https://dataiku.com/careers",
    "EdgeDB": "https://edgedb.com/careers",
    "Neon": "https://neon.tech/careers",
    "Turso": "https://turso.tech/careers",
    "SpaceX": "https://spacex.com/careers",
    "Rocket Lab": "https://rocketlab.com/careers",
    "Palantir": "https://palantir.com/careers",
    "Shield AI": "https://shield.ai/careers",
    "Mercury": "https://mercury.com/careers",
    "Pure Storage": "https://purestorage.com/careers",
    "Rubrik": "https://rubrik.com/careers",
    "Dragos": "https://dragos.com/careers",
    "Tanium": "https://tanium.com/careers",
    "Tenable": "https://tenable.com/careers",
    "CrowdStrike": "https://crowdstrike.com/careers",
    "SentinelOne": "https://sentinelone.com/careers",
    "Axiom": "https://axiom.ai/careers",
    "IAI": "https://iai.co.il/careers",
    "Apex": "https://apex.space/careers",
    "Impulse": "https://impulse.space/careers",
    "Aeva": "https://aeva.com/careers",
    "Shield": "https://shield.com/careers",
    "Stripe": "https://stripe.com/jobs",
    "Brex": "https://brex.com/careers",
    "Intercom": "https://intercom.com/careers",
    "Braze": "https://braze.com/careers",
    "Twilio": "https://twilio.com/careers",
    "Plaid": "https://plaid.com/careers",
    "Toast": "https://toasttab.com/careers",
    "Klaviyo": "https://klaviyo.com/careers",
    "Asana": "https://asana.com/careers",
    "Airtable": "https://airtable.com/careers",
    "Webflow": "https://webflow.com/careers",
    "Square": "https://squareup.com/careers",
    "Loom": "https://loom.com/careers",
    "Calendly": "https://calendly.com/careers",
    "Zapier": "https://zapier.com/careers",
    "Miro": "https://miro.com/careers",
    "A16Z": "https://a16z.com/careers",
}

GREENHOUSE_APIS = {
    "anthropic": "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs?content=true",
    "together": "https://boards-api.greenhouse.io/v1/boards/togetherai/jobs?content=true",
    "databricks": "https://boards-api.greenhouse.io/v1/boards/databricks/jobs?content=true",
    "scale": "https://boards-api.greenhouse.io/v1/boards/scaleai/jobs?content=true",
    "x": "https://boards-api.greenhouse.io/v1/boards/xai/jobs?content=true",
    "stability": "https://boards-api.greenhouse.io/v1/boards/stabilityai/jobs?content=true",
    "inflection": "https://boards-api.greenhouse.io/v1/boards/inflectionai/jobs?content=true",
    "nexus": "https://boards-api.greenhouse.io/v1/boards/nexus/jobs?content=true",
    "abacus": "https://boards-api.greenhouse.io/v1/boards/abacusai/jobs?content=true",
    "weave": "https://boards-api.greenhouse.io/v1/boards/weave/jobs?content=true",
    "figma": "https://boards-api.greenhouse.io/v1/boards/figma/jobs?content=true",
    "lightricks": "https://boards-api.greenhouse.io/v1/boards/lightricks/jobs?content=true",
    "typeface": "https://boards-api.greenhouse.io/v1/boards/typeface/jobs?content=true",
    "outrider": "https://boards-api.greenhouse.io/v1/boards/outrider/jobs?content=true",
    "fivetran": "https://boards-api.greenhouse.io/v1/boards/fivetran/jobs?content=true",
    "clickhouse": "https://boards-api.greenhouse.io/v1/boards/clickhouse/jobs?content=true",
    "materialize": "https://boards-api.greenhouse.io/v1/boards/materialize/jobs?content=true",
    "cloudflare": "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs?content=true",
    "fastly": "https://boards-api.greenhouse.io/v1/boards/fastly/jobs?content=true",
    "vercel": "https://boards-api.greenhouse.io/v1/boards/vercel/jobs?content=true",
    "yugabyte": "https://boards-api.greenhouse.io/v1/boards/yugabyte/jobs?content=true",
    "comet": "https://boards-api.greenhouse.io/v1/boards/comet/jobs?content=true",
    "dataiku": "https://boards-api.greenhouse.io/v1/boards/dataiku/jobs?content=true",
    "zscaler": "https://boards-api.greenhouse.io/v1/boards/zscaler/jobs?content=true",
    "okta": "https://boards-api.greenhouse.io/v1/boards/okta/jobs?content=true",
    "datadog": "https://boards-api.greenhouse.io/v1/boards/datadog/jobs?content=true",
    "newrelic": "https://boards-api.greenhouse.io/v1/boards/newrelic/jobs?content=true",
    "sumologic": "https://boards-api.greenhouse.io/v1/boards/sumologic/jobs?content=true",
    "elastic": "https://boards-api.greenhouse.io/v1/boards/elastic/jobs?content=true",
    "mongodb": "https://boards-api.greenhouse.io/v1/boards/mongodb/jobs?content=true",
    "planetscale": "https://boards-api.greenhouse.io/v1/boards/planetscale/jobs?content=true",
    "spacex": "https://boards-api.greenhouse.io/v1/boards/spacex/jobs?content=true",
    "rocketlab": "https://boards-api.greenhouse.io/v1/boards/rocketlab/jobs?content=true",
    "mercury": "https://boards-api.greenhouse.io/v1/boards/mercury/jobs?content=true",
    "purestorage": "https://boards-api.greenhouse.io/v1/boards/purestorage/jobs?content=true",
    "rubrik": "https://boards-api.greenhouse.io/v1/boards/rubrik/jobs?content=true",
    "dragos": "https://boards-api.greenhouse.io/v1/boards/dragos/jobs?content=true",
    "tanium": "https://boards-api.greenhouse.io/v1/boards/tanium/jobs?content=true",
    "axiom": "https://boards-api.greenhouse.io/v1/boards/axiom/jobs?content=true",
    "lincoln": "https://boards-api.greenhouse.io/v1/boards/lincoln/jobs?content=true",
    "trident": "https://boards-api.greenhouse.io/v1/boards/trident/jobs?content=true",
    "apex": "https://boards-api.greenhouse.io/v1/boards/apex/jobs?content=true",
    "anduril": "https://boards-api.greenhouse.io/v1/boards/andurilindustries/jobs?content=true",
    "stripe": "https://boards-api.greenhouse.io/v1/boards/stripe/jobs?content=true",
    "brex": "https://boards-api.greenhouse.io/v1/boards/brex/jobs?content=true",
    "intercom": "https://boards-api.greenhouse.io/v1/boards/intercom/jobs?content=true",
    "braze": "https://boards-api.greenhouse.io/v1/boards/braze/jobs?content=true",
    "twilio": "https://boards-api.greenhouse.io/v1/boards/twilio/jobs?content=true",
    "toast": "https://boards-api.greenhouse.io/v1/boards/toast/jobs?content=true",
    "klaviyo": "https://boards-api.greenhouse.io/v1/boards/klaviyo/jobs?content=true",
    "asana": "https://boards-api.greenhouse.io/v1/boards/asana/jobs?content=true",
    "airtable": "https://boards-api.greenhouse.io/v1/boards/airtable/jobs?content=true",
    "webflow": "https://boards-api.greenhouse.io/v1/boards/webflow/jobs?content=true",
    "square": "https://boards-api.greenhouse.io/v1/boards/square/jobs?content=true",
    "loom": "https://boards-api.greenhouse.io/v1/boards/loom/jobs?content=true",
    "calendly": "https://boards-api.greenhouse.io/v1/boards/calendly/jobs?content=true",
    "zapier": "https://boards-api.greenhouse.io/v1/boards/zapier/jobs?content=true",
    "miro": "https://boards-api.greenhouse.io/v1/boards/miro/jobs?content=true",
    "a16z": "https://boards-api.greenhouse.io/v1/boards/a16z/jobs?content=true",
}

ASHBY_APIS = {
}

LEVER_APIS = {
    "mistral": "https://api.lever.co/v0/postings/mistral?mode=json",
    "plaid": "https://api.lever.co/v0/postings/plaid?mode=json",
}

WORKDAY_APIS = {
}

KEYWORDS = re.compile(r'(software engineer|ai engineer|research scientist|research engineer|machine learning|llm|platform|sre|security|product)', re.I)
BAD_PHRASES = re.compile(r'(intern|manager|director|vp|head of|contractor|entry.level|apply now|submit|skip to|try claude|claude code|products|pricing|log in|overview|help|security|platform overview)', re.I)

def get_realistic_headers(referer=""):
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none" if not referer else "same-origin",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
        "Referer": referer,
    }

def is_likely_job_title(title: str) -> bool:
    if not title or len(title.strip()) < 15:
        return False
    if BAD_PHRASES.search(title):
        return False
    return bool(KEYWORDS.search(title))

def clean_title(title: str) -> str:
    title = re.sub(r'(New York City|San Francisco|Seattle|Bay Area|Remote|Apply|New York|London|Singapore|Overview).*', '', title, flags=re.I).strip()
    return re.sub(r'\s+', ' ', title).strip()

def clean_html(text: str) -> str:
    from html import unescape
    text = unescape(text)
    text = re.sub(r'<br\s*/?>', ' ', text)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def extract_short_description(elem):
    text = elem.get_text(strip=True)
    if 60 < len(text) < 400 and not re.search(r'©|privacy|terms|cookie', text, re.I):
        return text[:320] + "..." if len(text) > 320 else text
    parent = elem.parent
    if parent:
        p_text = parent.get_text(strip=True)
        if 80 < len(p_text) < 450 and not re.search(r'©|privacy', p_text, re.I):
            return p_text[:320] + "..."
    return ""

AI_ML_KEYWORDS = re.compile(r'(ai engineer|ml engineer|machine learning|deep learning|llm|nlp|natural language|computer vision|agent|agentic|generative|genai|artificial intelligence|data scientist|research scientist|research engineer|platform engineer|infrastructure|distributed systems|sre|security researcher|applied scientist)', re.I)
EXCLUDE_PHRASES = re.compile(r'(intern|internship|contractor|contract \(|\bco-op\b|entry level|graduate|student program|apprentice|summer 202|phd|postdoc|post-doc)', re.I)
REMOTE_ONLY = False
LOCATION_KEYWORDS = []

def set_location_filter(locations: list, remote_only: bool = False):
    global REMOTE_ONLY, LOCATION_KEYWORDS
    REMOTE_ONLY = remote_only
    LOCATION_KEYWORDS = [loc.lower() for loc in locations]

def matches_ai_ml_filter(title: str) -> bool:
    return bool(AI_ML_KEYWORDS.search(title))

def is_excluded_level(title: str) -> bool:
    return bool(EXCLUDE_PHRASES.search(title))

def matches_location_filter(location: str) -> bool:
    if not location:
        return False
    loc_lower = location.lower()
    if REMOTE_ONLY:
        return 'remote' in loc_lower or 'hybrid' in loc_lower
    if LOCATION_KEYWORDS:
        return any(kw in loc_lower for kw in LOCATION_KEYWORDS)
    return True  # No filter = accept all

def filter_jobs(jobs: list, include_intern: bool = False, min_level: str = "mid") -> list:
    filtered = []
    for job in jobs:
        title = job.get("job_title", "")
        location = job.get("location", "")
        if not matches_ai_ml_filter(title):
            continue
        if not include_intern and is_excluded_level(title):
            continue
        if not matches_location_filter(location):
            continue
        filtered.append(job)
    return filtered

def parse_args():
    parser = argparse.ArgumentParser(description="AI/Tech Job Scraper")
    parser.add_argument("--location", "-l", nargs="+", default=["Remote", "Bay Area"],
                        help="Location keywords to match (e.g., 'San Francisco' 'Bay Area' 'Remote')")
    parser.add_argument("--remote-only", action="store_true",
                        help="Only show remote/hybrid jobs")
    parser.add_argument("--include-interns", action="store_true",
                        help="Include internships and entry-level positions")
    parser.add_argument("--min-level", choices=["intern", "entry", "mid", "senior"], default="mid",
                        help="Minimum experience level")
    parser.add_argument("--output", "-o", default="data/results.yaml",
                        help="Output file path")
    parser.add_argument("--companies", nargs="*",
                        help="Specific companies to scrape (default: all)")
    return parser.parse_args()

def format_job_for_yaml(job: dict) -> dict:
    return {
        "title": job.get("job_title", ""),
        "location": job.get("location", "Bay Area / Remote"),
        "url": job.get("job_url", ""),
        "description": clean_html(job.get("description_snippet", ""))[:280] if job.get("description_snippet") else "",
        "source": job.get("source", "company")
    }

def try_greenhouse_api(company_key: str) -> list:
    api_url = GREENHOUSE_APIS.get(company_key)
    if not api_url:
        return []
    try:
        resp = requests.get(api_url, headers=get_realistic_headers(), timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            jobs = []
            for job in data.get("jobs", []):
                loc = job.get("location", {})
                location = loc.get("name", "Remote") if isinstance(loc, dict) else (loc or "Remote")
                jobs.append({
                    "job_title": job.get("title", ""),
                    "location": location,
                    "job_url": job.get("absolute_url", ""),
                    "description_snippet": job.get("content", "")[:300] if job.get("content") else "",
                    "salary_range": "",
                    "source": "greenhouse_api"
                })
            return jobs
    except Exception:
        pass
    return []

def try_ashby_api(company_key: str) -> list:
    api_url = ASHBY_APIS.get(company_key)
    if not api_url:
        return []
    try:
        resp = requests.get(api_url, headers=get_realistic_headers(), timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            jobs = []
            departments = data.get("departments", []) if isinstance(data, dict) else []
            for dept in departments:
                for job in dept.get("jobs", []):
                    jobs.append({
                        "job_title": job.get("title", ""),
                        "location": job.get("location", {}).get("name", "Bay Area / Remote") if isinstance(job.get("location"), dict) else "Bay Area / Remote",
                        "job_url": job.get("hostedUrl", ""),
                        "description_snippet": "",
                        "salary_range": "",
                        "source": "ashby_api"
                    })
            return jobs
    except Exception:
        pass
    return []

def try_lever_api(company_key: str) -> list:
    api_url = LEVER_APIS.get(company_key)
    if not api_url:
        return []
    try:
        resp = requests.get(api_url, headers=get_realistic_headers(), timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            jobs = []
            for job in data if isinstance(data, list) else data.get("data", []):
                jobs.append({
                    "job_title": job.get("text", "") or job.get("title", ""),
                    "location": job.get("location", "Bay Area / Remote"),
                    "job_url": job.get("absoluteUrl", "") or job.get("hostedUrl", ""),
                    "description_snippet": job.get("description", "")[:300] if job.get("description") else "",
                    "salary_range": "",
                    "source": "lever_api"
                })
            return jobs
    except Exception:
        pass
    return []

def try_all_apis(company_key: str) -> list:
    for api_fn, name in [
        (try_greenhouse_api, "Greenhouse"),
        (try_ashby_api, "Ashby"),
        (try_lever_api, "Lever"),
    ]:
        jobs = api_fn(company_key)
        if jobs:
            return jobs, name
    return [], ""

async def human_like_scroll(page, intensity=6):
    for _ in range(intensity):
        await page.evaluate("window.scrollBy(0, Math.random()*700 + 300)")
        await asyncio.sleep(random.uniform(0.6, 1.4))
    await asyncio.sleep(1.2)

async def apply_stealth_async(context):
    await context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
        Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
        window.chrome = { runtime: {} };
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
            Promise.resolve({ state: Notification.permission }) :
            originalQuery(parameters)
        );
        Object.defineProperty(navigator, 'permissions', { get: () => ({ query: () => Promise.resolve({ state: 'granted' }) }) });
    """)
    await context.set_extra_http_headers({
        "Accept-Language": "en-US,en;q=0.9",
    })
    await context.set_default_timeout(90000)

COMPANY_KEY_MAP = {
    "sierra": "sierra",
    "anthropic": "anthropic",
    "perplexity ai": "perplexity",
    "scale ai": "scale",
    "databricks": "databricks",
    "together ai": "together",
    "openai": "openai",
    "anduril": "anduril",
    "nvidia": "nvidia",
    "xai": "x",
    "adept": "adept",
    "character.ai": "characterai",
    "runway": "runway",
    "cohere": "cohere",
    "mistral ai": "mistral",
    "elevenlabs": "elevenlabs",
    "cerebras": "cerebras",
    "groq": "groq",
    "replicate": "replicate",
    "magic": "magic",
    "symbolic ai": "symbolic",
    "hugging face": "hugging",
    "stability ai": "stability",
    "inflection": "inflection",
    "nexus": "nexus",
    "abacus ai": "abacus",
    "weave": "weave",
    "figma": "figma",
    "palo alto networks": "paloalto",
    "cribl": "cribl",
    "clarifai": "clarifai",
    "snorkel": "snorkel",
    "superannotate": "superannotate",
    "cloudflare": "cloudflare",
    "mongodb": "mongodb",
    "datadog": "datadog",
    "elastic": "elastic",
    "vercel": "vercel",
    "fastly": "fastly",
    "okta": "okta",
    "zscaler": "zscaler",
    "lightricks": "lightricks",
    "typeface": "typeface",
    "clickhouse": "clickhouse",
    "planetscale": "planetscale",
    "new relic": "newrelic",
    "sumo logic": "sumologic",
    "fivetran": "fivetran",
    "yugabyte": "yugabyte",
    "materialize": "materialize",
    "outrider": "outrider",
    "comet": "comet",
    "dataiku": "dataiku",
    "edgedb": "edgedb",
    "neon": "neon",
    "turso": "turso",
    "spacex": "spacex",
    "rocket lab": "rocketlab",
    "palantir": "palantir",
    "shield ai": "shieldai",
    "mercury": "mercury",
    "pure storage": "purestorage",
    "rubrik": "rubrik",
    "dragos": "dragos",
    "tanium": "tanium",
    "tenable": "tenable",
    "crowdstrike": "crowdstrike",
    "sentinelone": "sentinelone",
    "axiom": "axiom",
    "iai": "iai",
    "apex": "apex",
    "lincoln": "lincoln",
    "trident": "trident",
    "shield": "shield",
    "stripe": "stripe",
    "brex": "brex",
    "intercom": "intercom",
    "braze": "braze",
    "twilio": "twilio",
    "plaid": "plaid",
    "toast": "toast",
    "klaviyo": "klaviyo",
    "asana": "asana",
    "airtable": "airtable",
    "webflow": "webflow",
    "square": "square",
    "loom": "loom",
    "calendly": "calendly",
    "zapier": "zapier",
    "miro": "miro",
    "a16z": "a16z",
}

def get_company_key(company_name: str) -> str:
    name_lower = company_name.lower().strip()
    if name_lower in COMPANY_KEY_MAP:
        return COMPANY_KEY_MAP[name_lower]
    return name_lower.replace(" ", "").replace(".", "")

async def scrape_company(page, company_name: str, base_url: str):
    print(f"  → Scraping {company_name}...")
    jobs = []
    seen = set()
    company_key = get_company_key(company_name)
    content = None

    api_jobs, api_name = try_all_apis(company_key)
    if api_jobs:
        print(f"    → Found {len(api_jobs)} jobs via {api_name} API for {company_name}")
        for job in api_jobs:
            key = f"{job['job_title'].lower()}|{job['job_url']}"
            if key not in seen:
                seen.add(key)
                jobs.append(job)

    if not jobs:
        try:
            timeout = 120000 if "anthropic" in base_url.lower() else 90000
            await page.goto(base_url, wait_until="commit", timeout=timeout)
            if "anthropic" in base_url.lower():
                await asyncio.sleep(5)
            await human_like_scroll(page, 10 if "anthropic" in base_url.lower() else 6)
            content = await page.content()
        except Exception as e:
            print(f"    Playwright failed for {company_name}: {e}")

    if content is None and not jobs:
        print(f"    Trying requests fallback for {company_name}...")
        try:
            headers = get_realistic_headers("https://www.google.com")
            r = requests.get(base_url, headers=headers, timeout=45, allow_redirects=True)
            r.raise_for_status()
            content = r.text
        except Exception as e:
            print(f"    Requests fallback failed for {company_name}: {e}")

    if content:
        soup = BeautifulSoup(content, "html.parser")

        candidates = soup.select("h1, h2, h3, h4, a[href*='job'], a[href*='position'], div[class*='job'], div[class*='card'], li[class*='position']")

        for elem in candidates:
            title = elem.get_text(strip=True)
            if not is_likely_job_title(title):
                continue

            link = elem.find("a") if elem.name != "a" else elem
            job_url = urljoin(base_url, link.get("href", "")) if link and link.get("href") else base_url

            key = f"{title.lower()}|{job_url}"
            if key in seen:
                continue
            seen.add(key)

            jobs.append({
                "job_title": clean_title(title),
                "location": "Bay Area / Remote",
                "job_url": job_url,
                "description_snippet": extract_short_description(elem),
                "salary_range": "",
                "source": "company"
            })

        if any(x in base_url.lower() for x in ["anthropic", "sierra", "perplexity", "greenhouse", "scale"]):
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if any(k in href for k in ["/jobs/", "/job/", "greenhouse.io/jobs", "position", "careers"]):
                    title = a.get_text(strip=True)
                    if is_likely_job_title(title):
                        full_url = urljoin(base_url, href)
                        key = f"{title.lower()}|{full_url}"
                        if key not in seen:
                            seen.add(key)
                            jobs.append({
                                "job_title": clean_title(title),
                                "location": "Bay Area / Remote",
                                "job_url": full_url,
                                "description_snippet": extract_short_description(a),
                                "salary_range": "",
                                "source": "company"
                            })

    print(f"    → Found {len(jobs)} unique jobs for {company_name}")
    return company_name, jobs

async def main():
    args = parse_args()
    
    print("\n" + "="*95)
    print("Bay Area AI/Tech Hiring Scraper - Enhanced Version")
    print("="*95)
    
    print(f"\nFilters:")
    print(f"  Location: {args.location if not args.remote_only else 'Remote only'}")
    print(f"  Include interns: {args.include_interns}")
    print(f"  Min level: {args.min_level}")
    
    set_location_filter(args.location, args.remote_only)
    
    companies_to_scrape = [
        {"name": name, "careers_url": url}
        for name, url in DEFAULT_COMPANIES.items()
        if not args.companies or name.lower() in [c.lower() for c in args.companies]
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1920, "height": 1080},
            locale="en-US"
        )
        page = await context.new_page()

        tasks = [scrape_company(page, comp["name"], comp["careers_url"]) for comp in companies_to_scrape]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        await browser.close()

    all_jobs_by_company = defaultdict(list)
    for result in results:
        if isinstance(result, tuple):
            company_name, jobs = result
            all_jobs_by_company[company_name].extend(jobs)

    # Apply filters
    all_filtered = defaultdict(list)
    for company, jobs in all_jobs_by_company.items():
        filtered = filter_jobs(jobs, include_intern=args.include_interns)
        if filtered:
            all_filtered[company] = filtered[:50]
            if len(filtered) > 50:
                all_filtered[company + " _truncated"] = True
                all_filtered[company + " _total"] = len(filtered)

    total_jobs = sum(len(jobs) for jobs in all_jobs_by_company.values())
    total_filtered = sum(len(jobs) for jobs in all_filtered.values() if isinstance(jobs, list))
    sources = defaultdict(int)
    for jobs in all_jobs_by_company.values():
        for job in jobs:
            sources[job.get("source", "unknown")] += 1

    output_data = {
        "summary": {
            "total_jobs": total_jobs,
            "total_filtered": total_filtered,
            "companies_scraped": len(all_jobs_by_company),
            "companies_with_jobs": sum(1 for jobs in all_jobs_by_company.values() if jobs),
            "companies_with_filtered_jobs": sum(1 for jobs in all_filtered.values() if isinstance(jobs, list) and jobs),
            "filters": {
                "location": args.location if not args.remote_only else ["Remote only"],
                "remote_only": args.remote_only,
                "include_interns": args.include_interns,
                "ai_ml_keywords": "ai engineer|ml|machine learning|llm|agent|data scientist|research|platform|sre"
            },
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "sources": dict(sources)
        },
        "companies": {}
    }

    for company in sorted(all_jobs_by_company.keys()):
        jobs = all_jobs_by_company[company]
        filtered = all_filtered.get(company, [])
        output_data["companies"][company] = {
            "count": len(jobs),
            "ai_ml_count": len(filtered),
            "jobs": [format_job_for_yaml(job) for job in filtered]
        }
        if len(filtered) > 50:
            output_data["companies"][company]["truncated"] = True
            output_data["companies"][company]["total_available"] = len(filtered)

    os.makedirs(os.path.dirname(args.output) or "data", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=120, allow_unicode=True)
    
    json_output = args.output.replace(".yaml", ".json").replace(".yml", ".json")
    with open(json_output, "w") as f:
        json.dump(output_data, f, indent=2)

    print("\n" + "="*95)
    print("SCRAPING COMPLETE")
    print("="*95)
    print(f"\nTotal: {output_data['summary']['total_jobs']} jobs | Filtered: {output_data['summary']['total_filtered']} jobs")
    print(f"Companies: {output_data['summary']['companies_with_jobs']} with jobs | {output_data['summary']['companies_with_filtered_jobs']} with filtered jobs")
    print("\nTop Hiring Companies:")
    top_companies = sorted(
        [(c, d["ai_ml_count"]) for c, d in output_data["companies"].items() if d["ai_ml_count"] > 0],
        key=lambda x: -x[1]
    )[:15]
    for company, count in top_companies:
        print(f"  • {company}: {count} jobs")
    print(f"\nResults saved to: {args.output}")

if __name__ == "__main__":
    asyncio.run(main())
