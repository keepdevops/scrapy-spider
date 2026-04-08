import asyncio
import re
import yaml
import os
import random
import sys
from datetime import datetime
from collections import defaultdict
from urllib.parse import urljoin

from playwright.async_api import async_playwright
from playwright_stealth import stealth_sync
from bs4 import BeautifulSoup

# Realistic User-Agents
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
]

DEFAULT_COMPANIES = {
    "SpaceX": "https://www.spacex.com/careers",
    "NVIDIA": "https://www.nvidia.com/en-us/about-nvidia/careers/",
    "Google": "https://www.google.com/careers",
    "xAI": "https://x.ai/careers",
    "Sierra": "https://sierra.ai/careers",
    "Anthropic": "https://www.anthropic.com/careers",
    "Scale AI": "https://scale.com/careers",
    "Robert Half": "https://www.roberthalf.com/us/en/jobs",
    "Databricks": "https://www.databricks.com/company/careers",
}

FALLBACK_PATHS = ["/jobs", "/careers/jobs", "/open-roles", "/positions", "/team/careers", "/join-us", "/work-with-us"]

KEYWORDS = re.compile(r'(software engineer|ai engineer|machine learning|ml engineer|llm|research scientist|backend|frontend|full stack|product manager|engineering manager|data engineer|staff engineer|principal engineer|applied scientist|agent engineer)', re.I)

BAD_PHRASES = ["skip to", "main content", "shape how ai", "our mission", "co-founders", "self.__next_f", "push([", "className", "children", "json", "policy", "cookie", "vertex ai"]

def is_likely_job_title(title: str) -> bool:
    t = title.strip().lower()
    if len(t) < 12 or len(t) > 280:
        return False
    if any(phrase in t for phrase in BAD_PHRASES):
        return False
    return bool(KEYWORDS.search(t)) or bool(re.search(r'(engineer|manager|scientist|lead|director|head of)', t, re.I))

async def scrape_company(page, company_name, base_url):
    print(f"  → Scraping {company_name}...")
    try:
        await page.goto(base_url, wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_timeout(8000)

        for _ in range(6):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(3500)

        content = await page.content()
        soup = BeautifulSoup(content, "html.parser")

        # Fallback paths if needed
        if len(soup.find_all(string=KEYWORDS)) < 5:
            for path in FALLBACK_PATHS:
                test_url = urljoin(base_url.rstrip('/') + '/', path.lstrip('/'))
                try:
                    await page.goto(test_url, wait_until="domcontentloaded", timeout=60000)
                    await page.wait_for_timeout(6000)
                    new_content = await page.content()
                    new_soup = BeautifulSoup(new_content, "html.parser")
                    if len(new_soup.find_all(string=KEYWORDS)) > 3:
                        content = new_content
                        print(f"    → Better results on {path}")
                        break
                except:
                    continue

        soup = BeautifulSoup(content, "html.parser")
        jobs = []

        potential = soup.select("h1, h2, h3, h4, a, li, div[role='listitem'], [class*='job'], [class*='role'], [class*='position'], .card, .listing")
        for elem in potential:
            title = elem.get_text(strip=True)
            if not is_likely_job_title(title):
                continue
            link = elem.find("a") or elem
            href = link.get("href")
            job_url = urljoin(base_url, href) if href else base_url

            jobs.append({
                "job_title": title[:250],
                "location": "Bay Area / Remote",
                "job_url": job_url,
                "description_snippet": "",
                "salary_range": "",
                "source": "company"
            })

        print(f"    → Found {len(jobs)} jobs for {company_name}")
        return company_name, jobs

    except Exception as e:
        print(f"    → Error on {company_name}: {e}")
        return company_name, []

async def main():
    print("\n" + "="*70)
    print("          Bay Area AI/Tech Hiring Scraper")
    print("="*70)

    config_path = "config_sf_startups.yaml"
    companies_to_scrape = []

    # 1. Try config first (target_companies)
    if os.path.exists(config_path):
        try:
            with open(config_path, encoding="utf-8") as f:
                config = yaml.safe_load(f) or {}
            target_list = config.get("target_companies", [])
            if target_list:
                print(f"Loaded {len(target_list)} companies from config_sf_startups.yaml")
                name_to_url = DEFAULT_COMPANIES.copy()
                companies_to_scrape = [
                    {"name": name, "careers_url": name_to_url.get(name, f"https://www.{name.lower().replace(' ', '').replace('.', '')}.com/careers")}
                    for name in target_list
                ]
        except Exception as e:
            print(f"Config warning: {e}")

    # 2. Interactive fallback if no config or no TTY
    if not companies_to_scrape:
        is_interactive = sys.stdin.isatty()
        if is_interactive:
            print("\nAvailable companies:")
            for i, name in enumerate(DEFAULT_COMPANIES.keys(), 1):
                print(f"  {i}. {name}")

            try:
                choice = input("\nEnter numbers separated by space (or 'all'): ").strip()
                if not choice or choice.lower() == "all":
                    selected = list(DEFAULT_COMPANIES.keys())
                else:
                    indices = [int(x.strip()) for x in choice.split() if x.strip().isdigit()]
                    selected = [list(DEFAULT_COMPANIES.keys())[i-1] for i in indices if 1 <= i <= len(DEFAULT_COMPANIES)]
                companies_to_scrape = [{"name": name, "careers_url": DEFAULT_COMPANIES[name]} for name in selected]
            except:
                print("Invalid input → using first 5 companies.")
                companies_to_scrape = [{"name": name, "careers_url": url} for name, url in list(DEFAULT_COMPANIES.items())[:5]]
        else:
            print("Non-interactive mode → scraping first 6 companies (SpaceX, NVIDIA, xAI, Sierra, Anthropic, Scale AI)")
            companies_to_scrape = [{"name": name, "careers_url": url} for name, url in list(DEFAULT_COMPANIES.items())[:6]]

    print(f"\nStarting parallel scrape for {len(companies_to_scrape)} companies...\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=random.choice(USER_AGENTS))
        stealth_sync(context)
        page = await context.new_page()

        # Run all scrapes in parallel
        tasks = [scrape_company(page, comp["name"], comp["careers_url"]) for comp in companies_to_scrape]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        await browser.close()

    all_jobs_by_company = defaultdict(list)
    for result in results:
        if isinstance(result, tuple):
            company_name, jobs = result
            all_jobs_by_company[company_name].extend(jobs)
        else:
            # Handle exception case
            print(f"  → Task failed: {result}")

    # Build output
    output_data = {
        "summary": {
            "total_hiring_companies": len(all_jobs_by_company),
            "total_jobs_found": sum(len(j) for j in all_jobs_by_company.values()),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "mode": "parallel"
        },
        "companies": {}
    }

    for company in sorted(all_jobs_by_company.keys()):
        output_data["companies"][company] = {
            "job_count": len(all_jobs_by_company[company]),
            "jobs": all_jobs_by_company[company]
        }

    os.makedirs("data", exist_ok=True)
    with open("data/results.yaml", "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=1000, allow_unicode=True)

    print("\n" + "="*70)
    print("SCRAPING COMPLETE (Parallel Mode)")
    print("="*70)
    print(f"Found {output_data['summary']['total_jobs_found']} jobs from {output_data['summary']['total_hiring_companies']} companies")
    print("Results saved to data/results.yaml\n")
    print("Summary:")
    for company, data in output_data["companies"].items():
        print(f"  • {company}: {data['job_count']} jobs")

if __name__ == "__main__":
    asyncio.run(main())
