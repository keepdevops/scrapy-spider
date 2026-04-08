import scrapy
import yaml
import os
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from hiring_finder.items import JobItem

class HiringCompaniesSpider(scrapy.Spider):
    name = "hiring_companies"

    def __init__(self, config_path="config_sf_startups.yaml", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.config_path = os.path.abspath(config_path)
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(self.config_path, encoding="utf-8") as f:
            self.config = yaml.safe_load(f)["crawler"]

        self.logger.info(f"Loaded config: {self.config_path}")

        self.start_urls = []
        self.source_map = {}

        for comp in self.config.get("companies", []):
            url = comp.get("careers_url")
            if url:
                self.start_urls.append(url)
                self.source_map[url] = {"name": comp.get("name"), "type": "company"}

        for src in self.config.get("startup_sources", []):
            url = src.get("base_url")
            if url:
                self.start_urls.append(url)
                self.source_map[url] = {"name": src.get("name"), "type": "startup_board"}

        self.roles_to_match = [r.lower() for r in self.config.get("roles_to_match", [])]

    custom_settings = {
        "DOWNLOAD_DELAY": 3.0,
        "ROBOTSTXT_OBEY": True,
        "USER_AGENT": "BayAreaHiringResearchBot/1.0",
    }

    def start_requests(self):
        for url in self.start_urls:
            source_info = self.source_map.get(url, {})
            self.logger.info(f"Starting crawl for {source_info.get('name')} at {url}")
            yield scrapy.Request(url, self.parse, meta={"source_info": source_info})

    def parse(self, response):
        source_info = response.meta.get("source_info", {})
        company = source_info.get("name", urlparse(response.url).netloc)

        self.logger.info(f"Parsing {company} | Status: {response.status}")

        soup = BeautifulSoup(response.text, 'html.parser')

        # Look for potential job titles
        potential_titles = soup.find_all(string=lambda text: text and any(role in text.lower() for role in self.roles_to_match))

        found = 0
        for text in potential_titles:
            title = text.strip()
            if len(title) < 10:
                continue

            # Find the closest link
            link = text.parent.find('a') if text.parent else None
            job_url = response.urljoin(link['href']) if link and link.get('href') else response.url

            self.logger.info(f"Found job: {title} at {company}")
            found += 1

            yield JobItem({
                "job_title": title,
                "company": company,
                "location": "Bay Area",
                "job_url": job_url,
                "description_snippet": "",
                "source": source_info.get("type", "company"),
            })

        self.logger.info(f"Finished {company}. Found {found} potential jobs.")

        # Try pagination
        next_page = soup.find('a', string=re.compile(r'next|more|load', re.I))
        if next_page and next_page.get('href'):
            yield scrapy.Request(response.urljoin(next_page['href']), self.parse, meta={"source_info": source_info})
