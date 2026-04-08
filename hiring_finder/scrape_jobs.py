#!/usr/bin/env python3
"""
Bay Area AI/Tech/Startup Job Scraper - Tight Clean YAML (Expanded)
"""

import yaml
import requests
from bs4 import BeautifulSoup
import os
from collections import defaultdict
import re
from urllib.parse import urljoin
from datetime import datetime

def load_config(config_path="config_sf_startups.yaml"):
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)["crawler"]

def is_real_job_title(title: str) -> bool:
    """Very strict filter: remove React garbage, marketing, and non-job text"""
    if not title or len(title.strip()) < 25:
        return False
    t = title.lower().strip()
    bad_phrases = [
        'skip to', 'policy', 'mission', 'about us', 'how ai', 'vertex ai', 'google cloud',
        'shape how', 'want to help', 'co-founders', 'one thing worth knowing',
        'frequently asked', 'self.__next_f', 'push([', 'children:', 'className',
        'json', 'posthog', '!function(t,e)', 'og:title', 'twitter:'
    ]
    if any(phrase in t for phrase in bad_phrases):
        return False
    # Must contain at least one job-related keyword
    job_keywords = ['engineer', 'engineering', 'ai ', 'ml ', 'research', 'scientist', 'founder', 'backend', 'frontend', 'full stack']
    return any(kw in t for kw in job_keywords)

def main():
    config = load_config()
    print("=== Bay Area AI/Tech/Startup Job Scraper - Tight Clean YAML ===")

    jobs_by_company = defaultdict(list)
    headers = {"User-Agent": "BayAreaHiringResearchBot/1.0"}

    companies = config.get("companies", []) + [
        {"name": "xAI", "careers_url": "https://x.ai/careers"},
        {"name": "Sierra", "careers_url": "https://sierra.ai/careers"},
        {"name": "Adept", "careers_url": "https://www.adept.ai/careers"},
        {"name": "Inflection", "careers_url": "https://inflection.ai/careers"},
        {"name": "Databricks", "careers_url": "https://www.databricks.com/company/careers"},
        {"name": "Cohere", "careers_url": "https://cohere.com/careers"},
        {"name": "Together AI", "careers_url": "https://www.together.ai/careers"},
        {"name": "Character.AI", "careers_url": "https://character.ai/careers"},
        {"name": "ElevenLabs", "careers_url": "https://elevenlabs.io/careers"},
        {"name": "Runway", "careers_url": "https://runwayml.com/careers"},
    ]

    for comp in companies:
        company = comp.get("name")
        url = comp.get("careers_url")
        if not url: continue

        print(f"Scraping {company} at {url}...")

        try:
            r = requests.get(url, headers=headers, timeout=30)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")

            keywords = r'(software engineer|ai engineer|machine learning|python|llm|research scientist|backend|frontend|full stack|founder|engineering|agent)'
            text_nodes = soup.find_all(string=re.compile(keywords, re.I))

            found = 0
            for text in text_nodes:
                title = text.strip()
                if not is_real_job_title(title):
                    continue

                link = text.parent.find('a') if text.parent else None
                job_url = urljoin(url, link['href']) if link and link.get('href') else url

                job_data = {
                    "job_title": title,
                    "location": "Bay Area / Remote",
                    "job_url": job_url,
                    "description_snippet": ""
                }

                jobs_by_company[company].append(job_data)
                found += 1

            print(f"  Found {found} real jobs for {company}")

        except Exception as e:
            print(f"Error scraping {company}: {e}")

    # Clean grouped YAML
    output_data = {
        "summary": {
            "total_hiring_companies": len(jobs_by_company),
            "total_jobs_found": sum(len(jobs) for jobs in jobs_by_company.values()),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        },
        "companies": {}
    }

    for company in sorted(jobs_by_company.keys()):
        output_data["companies"][company] = {
            "job_count": len(jobs_by_company[company]),
            "jobs": jobs_by_company[company]
        }

    output_file = "data/results.yaml"
    os.makedirs("data", exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=1000, allow_unicode=True)

    print(f"\nScraping finished!")
    print(f"Found {sum(len(j) for j in jobs_by_company.values())} real jobs from {len(jobs_by_company)} companies")
    print(f"Clean YAML saved to {output_file}")

if __name__ == "__main__":
    main()
