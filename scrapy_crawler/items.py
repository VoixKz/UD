# Define here the models for your scraped items
#
# See documentation in:
# https://docs.scrapy.org/en/latest/topics/items.html

import scrapy


class UniversityItem(scrapy.Item):
    url = scrapy.Field()
    title = scrapy.Field()
    clean_text = scrapy.Field()
    raw_html = scrapy.Field()
    timestamp = scrapy.Field()
    status_code = scrapy.Field()