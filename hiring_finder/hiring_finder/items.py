import scrapy

class JobItem(scrapy.Item):
    job_title = scrapy.Field()
    company = scrapy.Field()
    location = scrapy.Field()
    job_url = scrapy.Field()
    description_snippet = scrapy.Field()
    source = scrapy.Field()
