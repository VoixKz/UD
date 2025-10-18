import scrapy
from scrapy_crawler.items import UniversityItem
from urllib.parse import urlparse
import json

class UniversitySpider(scrapy.Spider):
    name = "university_spider"
    
    def __init__(self, urls=None, *args, **kwargs):
        super(UniversitySpider, self).__init__(*args, **kwargs)
        if urls:
            if isinstance(urls, str):
                # Если URL переданы как JSON строка
                self.start_urls = json.loads(urls)
            else:
                self.start_urls = urls
        else:
            self.start_urls = []
    
    def start_requests(self):
        for url in self.start_urls:
            yield scrapy.Request(
                url=url,
                callback=self.parse,
                errback=self.errback_handler,
                meta={'dont_retry': True}
            )
    
    def parse(self, response):
        item = UniversityItem()
        item['url'] = response.url
        item['title'] = response.css('title::text').get()
        item['raw_html'] = response.text
        item['status_code'] = response.status
        item['timestamp'] = response.headers.get('Date', '').decode('utf-8')
        
        self.logger.info(f"Successfully scraped: {response.url}")
        yield item
    
    def errback_handler(self, failure):
        self.logger.error(f"Request failed: {failure.request.url}")