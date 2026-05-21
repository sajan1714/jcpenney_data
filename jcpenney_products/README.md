# Jcpenney Scrapy Spider

This project is used to scrape product data from the jcpenney website using Scrapy and Playwright.

The spider first collects product URLs from the jcpenney search API and then opens each product page to extract product information.

## Data Collected

- Product Name
- Product URL
- Current Price
- Original Price
- Product Features
- Description
- Bullet Points
- Image URLs
- Rating
- Review Count
- Product Variant Data

## Requirements

- Python 3.10+
- Scrapy
- Playwright
- scrapy-playwright

## Install Dependencies

```bash
pip install scrapy playwright scrapy-playwright
```

Install Playwright browser:

```bash
playwright install
```

## Python Modules Used

- scrapy
- scrapy-playwright
- playwright
- json
- random

## How to Run

Open terminal inside the project folder and run:

```bash
scrapy crawl jcpenney
```

## Output

After running the spider, data will be saved in:

```bash
output.json
```

## Notes

- The spider currently scrapes the first 2 pages of products.
- Duplicate product URLs are skipped.
- Playwright is used to handle dynamic product pages.
- Output format is JSON.