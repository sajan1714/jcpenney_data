import json
import random
import scrapy
from scrapy_playwright.page import PageMethod
from ..items import JcpenneyProductsItem


# Generate randomized browser headers
def get_headers():

    uav = random.randint(120, 148)

    uas = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{}.0.{}.{} Safari/537.{}'

    ua = uas.format(uav, random.randint(2000, 6000), random.randint(10, 99), random.randint(10, 99))

    return {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'accept-language': 'en-US,en;q=0.9',
        'origin': 'https://www.jcpenney.com',
        'referer': 'https://www.jcpenney.com/',
        'sec-ch-ua': f'"Chromium";v="{uav}", "Google Chrome";v="{uav}", "Not:A-Brand";v="99"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-site',
        'user-agent': ua
    }


class JcpenneySpider(scrapy.Spider):
    name = "jcpenney"
    allowed_domains = ["jcpenney.com"]

    custom_settings = {
        "DOWNLOAD_DELAY": 2,
        "CONCURRENT_REQUESTS": 4,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 4,
        "RETRY_ENABLED": True,
        "RETRY_HTTP_CODES": [403, 429, 408, 401],
        "FEEDS": {
            "output.json": {
                "format": "json",
                "indent": 4,
                "overwrite": True,
                "encoding": "utf-8"
            }
        },
        "DOWNLOAD_HANDLERS": {
            "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
            "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        },

        "TWISTED_REACTOR": "twisted.internet.asyncioreactor.AsyncioSelectorReactor",
        "PLAYWRIGHT_BROWSER_TYPE": "chromium",
        "PLAYWRIGHT_LAUNCH_OPTIONS": {"headless": False,
                                      "args": ["--disable-blink-features=AutomationControlled",
                                               "--disable-http2",
                                               "--no-sandbox"
                                               ]},
        "PLAYWRIGHT_MAX_CONTEXTS": 1,
        "PLAYWRIGHT_MAX_PAGES_PER_CONTEXT": 4,
    }

    def __init__(self):

        self.scraped_urls = set()

    # Start scraping from jcpenney search api
    def start_requests(self):

        url = "https://search-api.jcpenney.com/v1/search-service/s?productGridView=medium&searchTerm=tshirt&page=1&responseType=organic"

        yield scrapy.Request(url=url, headers=get_headers(), callback=self.parse, meta={"page": 1})

    # Parse search api response and collect product urls
    def parse(self, response):

        current_page = response.meta.get("page", 1)

        data = json.loads(response.text)

        products = data.get("organicZoneInfo", {}).get("products", [])

        for product in products:

            product_url = product.get("pdpUrl")

            if not product_url:
                continue

            if not product_url.startswith("http"):
                product_url = "https://www.jcpenney.com" + product_url

            if product_url in self.scraped_urls:
                continue

            self.scraped_urls.add(product_url)

            yield scrapy.Request(
                url=product_url,
                headers=get_headers(),
                callback=self.parse_product,
                meta={"playwright": True,
                      "playwright_page_methods": [
                          PageMethod("wait_for_selector",
                                     '//div[@data-automation-id="product-content-block"]//span[@data-automation-id="at-price-value"]',
                                     timeout=60000)
                                    ]}
            )

        if current_page < 2:
            next_page = current_page + 1
            next_url = f"https://search-api.jcpenney.com/v1/search-service/s?productGridView=medium&searchTerm=tshirt&page={next_page}&responseType=organic"

            yield scrapy.Request(url=next_url, headers=get_headers(), callback=self.parse, meta={"page": next_page})

    # Extract detailed product information
    async def parse_product(self, response):

        try:

            selector = scrapy.Selector(text=response.text)

            product_name = selector.xpath('//h1[@aria-label="productTitle"]/text()').get()

            current_price = selector.xpath('//div[@data-automation-id="product-content-block"]//span[@data-automation-id="at-price-value"]/text()').get()

            original_price = selector.xpath('//div[@data-automation-id="product-content-block"]//span[@data-automation-id="price-original-price"]/text()').get()

            features = ", ".join([x.strip() for x in selector.xpath('//div[@data-automation-id="at-key-features"]//li/div/text()').getall() if x.strip()]) or None

            description_list = []

            for text in selector.xpath('//section[@id="productDescriptionContainer"]//text()[not(ancestor::ul) and normalize-space()]').getall():

                text = text.strip()
                if text:
                    description_list.append(text)

            description = " ".join(description_list) or None

            bullet_points = selector.xpath('//ul[@div="bulletedCopy"]/li/text()').getall()

            image_urls = set()
            for img in selector.xpath('//div[@id="product-image-wrapper"]//img[@alt]/@src').getall():
                image_urls.add(img if img.startswith("https://") else f"https:{img}")

            image_urls = list(image_urls)

            product_json = {}
            json_data = selector.xpath('//script[@type="application/ld+json" and contains(text(),"offers")]/text()').get()

            if json_data:
                try:
                    product_json = json.loads(json_data)
                except Exception as e:
                    print(f"json_error: {e}")

            rating = product_json.get("aggregateRating", {}).get("ratingValue")

            review_count = product_json.get("aggregateRating", {}).get("reviewCount")

            variant_keys = product_json.get("variesBy", [])

            options = []

            for variant in product_json.get("hasVariant", []):

                option = {
                    "url": variant.get("url"),
                    "availability": variant.get("offers", {}).get("availability", "").split("/")[-1]
                }

                for key in variant_keys:
                    option[key] = variant.get(key)

                options.append(option)

            item = JcpenneyProductsItem()

            item["url"] = response.url

            item["product_name"] = product_name

            item["current_price"] = current_price

            item["original_price"] = original_price

            item["product_features"] = features

            item["description"] = description

            item["bullet_points"] = bullet_points

            item["image_urls"] = image_urls

            item["rating"] = rating

            item["review_count"] = review_count

            item["options_data"] = options

            yield item

        except Exception as e:

            self.logger.error(f"product_error: {e}")
