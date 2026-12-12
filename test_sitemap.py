


import asyncio
import httpx
from bs4 import BeautifulSoup

from ingest import (
    SITEMAP_URL,
    read_sitemap,
    get_with_retries,
    extract_page,
    REQUEST_DELAY_SECONDS,
)

async def main():
    async with httpx.AsyncClient(
        timeout=30,
        follow_redirects=True
    ) as client:

        articles = await read_sitemap(client, SITEMAP_URL)
        sample_urls = sorted(articles.keys())[:3]

        print("\nTESTING 3 REAL ARTICLES\n")

        for url in sample_urls:
            print("URL:", url)

            try:
                response = await get_with_retries(client, url)
                soup = BeautifulSoup(response.text, "lxml")

                title, content, headings, images = extract_page(
                    soup,
                    url,
                    articles[url].get("sitemap_images", [])
                )

                print("HTTP status:", response.status_code)
                print("Title:", title)
                print("Content length:", len(content))
                print("Headings found:", len(headings))
                print("Images found:", len(images))
                print("Content preview:", content[:250])

            except Exception as error:
                print("ERROR:", error)

            print("-" * 60)
            await asyncio.sleep(REQUEST_DELAY_SECONDS)

asyncio.run(main())