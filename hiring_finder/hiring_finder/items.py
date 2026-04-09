import scrapy
from datetime import datetime

class JobItem(scrapy.Item):
    job_title = scrapy.Field()
    company = scrapy.Field()
    location = scrapy.Field()
    job_url = scrapy.Field()
    description_snippet = scrapy.Field()
    source = scrapy.Field()


class SalaryItem(scrapy.Item):
    company = scrapy.Field()
    role = scrapy.Field()
    level = scrapy.Field()
    base_min = scrapy.Field()
    base_max = scrapy.Field()
    equity_annualized = scrapy.Field()
    tc_median = scrapy.Field()
    location = scrapy.Field()
    data_points = scrapy.Field()
    source = scrapy.Field()
    last_updated = scrapy.Field()
