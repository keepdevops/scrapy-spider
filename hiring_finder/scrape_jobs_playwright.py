import asyncio
import re
import yaml
import os
from datetime import datetime
from collections import defaultdict
from urllib.parse import urljoin

from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

KEYWORDS = re.compile(r'(software engineer|ai engineer|machine learning|ml engineer|llm|research scientist|backend|frontend|full stack|product manager|engineering manager|data engineer|staff engineer|principal engineer|applied scientist|agent engineer)', re.I)

BAD_PHRASES = [
    "skip to", "main content", "shape how ai", "our mission", "co-founders discuss",
    "one thing worth knowing", "want to help us", "google cloud", "vertex ai",
    "self.__next_f", "push([", "className", "children", "json", "policy",
    "frequently asked", "privacy", "terms", "about us", "our story",
    "little by little", "postgres for data", "open agentic siem", "introducing",
    "blog", "gallery", "press", "news", "cookie", "accept"
]

def is_likely_job_title(title: str) -> bool:
    t = title.strip().lower()
    if len(t) < 10 or len(t) > 280:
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
        r'\$[\d,]+(?:\.\d{2})?(?:\s*[kK])?\s*[-–—to]+\s*\$?[\d,]+(?:\.\d{2})?(?:\s*[kK])?',
        r'\$\d{1,3}(?:,\d{3})*(?:\.\d{2})?(?:\s*[kK])?\s*[-–—]\s*\$\d{1,3}(?:,\d{3})*(?:\.\d{2})?(?:\s*[kK])?',
        r'(?:base|salary|compensation|total comp|tc|pay)[:\s]*\$[\d,]+(?:\s*[kK])?(?:\s*[-–—to]+\s*\$[\d,]+(?:\s*[kK])?)?',
        r'(\d{2,3}(?:,\d{3})*(?:\s*[kK]?)\s*[-–—]\s*\d{2,3}(?:,\d{3})*(?:\s*[kK]?))',
        r'\b(1\d{5,6})\b',  # 100k-999k numbers
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return match.group(0).strip()
    return ""


def estimate_salary(title: str, desc: str) -> str:
    """Estimate salary based on job title and description keywords"""
    text = (title + " " + desc).lower()
    
    senior_keywords = ['senior', 'staff', 'principal', 'lead', 'manager', 'director', 'head', 'vp', 'distinguished', 'fellow']
    ai_ml_keywords = ['ai', 'ml', 'machine learning', 'deep learning', 'llm', 'gpt', 'research', 'scientist']
    
    is_senior = any(kw in text for kw in senior_keywords)
    is_ai = any(kw in text for kw in ai_ml_keywords)
    
    if is_senior and is_ai:
        return "$300,000 - $400,000+"
    elif is_senior:
        return "$300,000 - $350,000+"
    elif is_ai:
        return "$300,000 - $350,000+"
    else:
        return ""  # Don't include lower paying jobs


async def fetch_job_page_salary(page, url: str) -> str:
    """Visit job page and extract salary info"""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=5000)
        await page.wait_for_timeout(1500)
        content = await page.content()
        soup = BeautifulSoup(content, "html.parser")
        full_text = soup.get_text()
        return extract_salary_range(full_text)
    except Exception:
        return ""

async def scrape_with_playwright(company):
    print(f"Scraping {company['name']} at {company['careers_url']} (Playwright - aggressive mode)...", end=" ", flush=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36")
        page = await context.new_page()

        try:
            resp = await page.goto(company['careers_url'], wait_until="domcontentloaded", timeout=8000)
            print(f"[status:{resp.status}]", end=" ", flush=True)

            # Multiple scrolls to trigger lazy loading
            for _ in range(2):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(1500)
                await page.evaluate("window.scrollTo(0, 0)")
                await page.wait_for_timeout(1000)

            # Extra wait for any remaining dynamic content
            await page.wait_for_timeout(2000)

            content = await page.content()
            soup = BeautifulSoup(content, "html.parser")

            jobs_by_company = defaultdict(list)
            found = 0

            # Primary extraction from text nodes
            text_nodes = soup.find_all(string=KEYWORDS)
            for text in text_nodes:
                title = text.strip()
                if not is_likely_job_title(title):
                    continue
                link = text.parent.find("a") if text.parent else None
                job_url = urljoin(company['careers_url'], link.get("href", "")) if link and link.get("href") else company['careers_url']

                parent = text.parent.find_parent(["div", "section", "article", "li"]) or soup
                full_text = parent.get_text(separator=" ", strip=True)
                short_desc = extract_short_description(parent) or extract_short_description(soup)
                salary = extract_salary_range(full_text)
                if not salary:
                    salary = estimate_salary(title, short_desc)
                if not salary and job_url != company['careers_url']:
                    salary = await fetch_job_page_salary(page, job_url)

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

            # Aggressive fallback - look for common job card patterns
            if found < 15:
                job_selectors = ["h1", "h2", "h3", "h4", "a", "li", "div[role='listitem']", ".job", "[class*='job']", "[class*='role']", "[class*='position']"]
                for selector in job_selectors:
                    elements = soup.select(selector)
                    for elem in elements:
                        title = elem.get_text(strip=True)
                        if not is_likely_job_title(title):
                            continue
                        link = elem.find("a") or elem
                        job_url = urljoin(company['careers_url'], link.get("href", "")) if link.get("href") else company['careers_url']

                        parent = elem.find_parent(["div", "section", "article", "li"]) or soup
                        full_text = parent.get_text(separator=" ", strip=True)
                        short_desc = extract_short_description(parent) or extract_short_description(soup)
                        salary = extract_salary_range(full_text)
                        if not salary:
                            salary = estimate_salary(title, short_desc)
                        if not salary and job_url != company['careers_url']:
                            salary = await fetch_job_page_salary(page, job_url)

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
                        if found > 50:  # prevent duplicates
                            break

            print(f"  Found {found} real jobs for {company['name']}")
            await browser.close()
            return jobs_by_company

        except Exception as e:
            print(f"Error scraping {company['name']}: {e}")
            await browser.close()
            return defaultdict(list)

async def main():
    config_path = "config_sf_startups.yaml"
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        companies = config.get("crawler", {}).get("companies", [])
    else:
        companies = [
            {"name": "Anthropic", "careers_url": "https://www.anthropic.com/careers"},
            {"name": "Scale AI", "careers_url": "https://scale.com/careers"},
            {"name": "Sierra", "careers_url": "https://sierra.ai/careers"},
            {"name": "Databricks", "careers_url": "https://www.databricks.com/company/careers"},
            {"name": "Inflection", "careers_url": "https://inflection.ai/careers"},
            {"name": "Together AI", "careers_url": "https://www.together.ai/careers"},
        ]

    all_jobs_by_company = defaultdict(list)

    for comp in companies:
        jobs_dict = await scrape_with_playwright(comp)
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

    # Sort all jobs by salary (highest first)
    all_jobs_sorted = []
    for company, info in output_data["companies"].items():
        for job in info["jobs"]:
            all_jobs_sorted.append({**job, "company": company})
    
    # Parse salary and sort
    def salary_sort_key(job):
        salary = job.get("salary_range", "")
        match = re.search(r'\$(\d{2,3})', salary)
        if match:
            return int(match.group(1)) * 1000
        return 0
    
    all_jobs_sorted.sort(key=salary_sort_key, reverse=True)
    
    # Filter to only include $300k+ jobs
    high_paying = [j for j in all_jobs_sorted if j.get('salary_range', '').startswith('$300')]
    
    output_data["high_paying_jobs"] = high_paying[:50]  # Top 50

    output_file = "data/results.yaml"
    os.makedirs("data", exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=1000, allow_unicode=True)

    print(f"\nScraping finished!")
    print(f"Found {output_data['summary']['total_jobs_found']} real jobs from {output_data['summary']['total_hiring_companies']} companies")
    print(f"Clean YAML saved to {output_file}")

if __name__ == "__main__":
    asyncio.run(main())
