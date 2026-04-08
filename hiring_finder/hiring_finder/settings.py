BOT_NAME = 'hiring_finder'

SPIDER_MODULES = ['hiring_finder.spiders']
NEWSPIDER_MODULE = 'hiring_finder.spiders'

ROBOTSTXT_OBEY = True
USER_AGENT = 'BayAreaHiringResearchBot/1.0'

DOWNLOAD_DELAY = 4.0
CONCURRENT_REQUESTS_PER_DOMAIN = 1

# Playwright settings
DOWNLOAD_HANDLERS = {
    "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
}
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
