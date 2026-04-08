import asyncio
import re
import yaml
import os
import random
from datetime import datetime
from collections import defaultdict
from urllib.parse import urljoin

from playwright.async_api import async_playwright
from playwright_stealth import stealth
from bs4 import BeautifulSoup

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36"
]

KEYWORDS = re.compile(r'(software engineer|ai engineer|machine learning|ml engineer|llm|research scientist|backend|frontend|full stack|product manager|engineering manager|data engineer|staff engineer|principal engineer|applied scientist|agent engineer)', re.I)

BAD_PHRASES = ["skip to", "main content", "shape how ai", "our mission", "co-founders", "self.__next_f", "push([", "className", "children", "json", "policy", "cookie"]

def is_likely_job_title(title: str) -> bool:
    t = title.strip().lower()
    if len(t) < 12 or len(t) > 280:
        return False
    if any(phrase in t for phrase in BAD_PHRASES):
        return False
    return bool(KEYWORDS.search(t)) or bool(re.search(r'(engineer|manager|scientist|lead|director|head of)', t, re.I))

def extract_short_description(soup) -> str:
    meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    if meta and meta.get("content"):
        desc = meta["content"].strip()
        return (desc[:220] + "...") if len(desc) > 220 else desc
    paragraphs = soup.find_all("p")
    for p in paragraphs[:8]:
        text = p.get_text(strip=True)
        if 40 < len(text) < 320 and not any(bad in text.lower() for bad in BAD_PHRASES):
            return (text[:250] + "...") if len(text) > 250 else text
    return ""

def extract_salary_range(text: str) -> str:
    patterns = [
        r'\$\d{1,3}(?:,\d{3})?(?:k?)\s*[-–—]\s*\$\d{1,3}(?:,\d{3})?(?:k?)',
        r'(?:base|tc|total comp|compensation|salary)[:\s]*\$?\d{1,3}(?:,\d{3})?(?:k?)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return match.group(0).strip()
    return ""

async def scrape_with_stealth(company):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Scraping {company['name']} → {company['careers_url']}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=random.choice(USER_AGENTS))
        await stealth(context)
        page = await context.new_page()

        try:
            await page.goto(company['careers_url'], wait_until="domcontentloaded", timeout=90000)
            await page.wait_for_timeout(12000)

            # Scroll aggressively
            for _ in range(5):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(3000)

            content = await page.content()
            soup = BeautifulSoup(content, "html.parser")

            jobs_by_company = defaultdict(list)
            found = 0

            # Primary + AshbyHQ fallback
            potential = soup.select("h1, h2, h3, h4, a, li, div[role='listitem'], [class*='job'], [class*='role'], [class*='position'], .card")
            for elem in potential:
                title = elem.get_text(strip=True)
                if not is_likely_job_title(title):
                    continue
                link = elem.find("a") or elem
                job_url = urljoin(company['careers_url'], link.get("href", "")) if link.get("href") else company['careers_url']

                parent = elem.find_parent(["div", "section", "article", "li"]) or soup
                full_text = parent.get_text(separator=" ", strip=True)
                short_desc = extract_short_description(parent) or extract_short_description(soup)
                salary = extract_salary_range(full_text)

                job_data = {
                    "job_title": title,
                    "location": "Bay Area / Remote",
                    "job_url": job_url,
                    "description_snippet": short_desc,
                    "salary_range": salary,
                    "source": "company"
                }
                jobs_by_company[company['name']].append(job_data)
                found += 1
                if found > 100:
                    break

            print(f"  → Found {found} real jobs for {company['name']}")
            await browser.close()
            return jobs_by_company

        except Exception as e:
            print(f"  → Error on {company['name']}: {e}")
            await browser.close()
            return defaultdict(list)

async def main():
    config_path = "config_sf_startups.yaml"
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        companies = config.get("companies", [])
    else:
        companies = [
            {"name": "Anthropic", "careers_url": "https://www.anthropic.com/careers"},
            {"name": "Scale AI", "careers_url": "https://scale.com/careers"},
            {"name": "Sierra", "careers_url": "https://sierra.ai/careers"},
            {"name": "Databricks", "careers_url": "https://www.databricks.com/company/careers"},
            {"name": "Inflection", "careers_url": "https://inflection.ai/careers"},
            {"name": "Together AI", "careers_url": "https://www.together.ai/careers"},
            {"name": "Nvidia", "careers_url": "https://www.nvidia.com/en-us/about-nvidia/careers/"},
            {"name": "SpaceX", "careers_url": "https://www.spacex.com/careers"},
            {"name": "Robert Half", "careers_url": "https://www.roberthalf.com/us/en/jobs"},
        ]

    all_jobs_by_company = defaultdict(list)

    for comp in companies:
        jobs_dict = await scrape_with_stealth(comp)
        for cname, jlist in jobs_dict.items():
            all_jobs_by_company[cname].extend(jlist)

    output_data = {
        "summary": {
            "total_hiring_companies": len(all_jobs_by_company),
            "total_jobs_found": sum(len(jobs) for jobs in all_jobs_by_company.values()),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        },
        "companies": {}
    }

    for company in sorted(all_jobs_by_company.keys()):
        output_data["companies"][company] = {
            "job_count": len(all_jobs_by_company[company]),
            "jobs": all_jobs_by_company[company]
        }

    output_file = "data/results.yaml"
    os.makedirs("data", exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=1000, allow_unicode=True)

    print(f"\n=== Stealth scraping finished ===")
    print(f"Found {output_data['summary']['total_jobs_found']} real jobs from {output_data['summary']['total_hiring_companies']} companies")
    print(f"Results saved to {output_file}")

if __name__ == "__main__":
    asyncio.run(main())
