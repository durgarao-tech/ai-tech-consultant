
import asyncio
import json
import re
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, urlparse
import xml.etree.ElementTree as ET

import httpx
from bs4 import BeautifulSoup


SITEMAP_URL = (
    "https://support.brilliantdirectories.com/support/sitemap.xml"
)

ALLOWED_HOST = "support.brilliantdirectories.com"

DATA_DIR = Path("data")
OUTPUT_FILE = DATA_DIR / "articles.json"
CHECKPOINT_FILE = DATA_DIR / "checkpoint.json"

HEADERS = {
    "User-Agent": "AI-Tech-Consultant-Student-Project/1.0"
}

RECRAWL_ALL = False
REFRESH_AFTER_DAYS = 7

REQUEST_DELAY_SECONDS = 1
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 2
BATCH_SIZE = 10

CONTENT_SELECTORS = [
    "[itemprop='articleBody']",
    ".solution-content",
    ".article-body",
    ".solution-body",
    ".article-content",
    ".solution-content-wrapper",
    "article",
    "main",
    "#content",
]

RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def is_allowed_url(url):
    """Allow only HTTP(S) URLs on the official support website."""
    parsed = urlparse(url)

    return (
        parsed.scheme in ("http", "https")
        and parsed.netloc.lower() == ALLOWED_HOST
    )
def is_article_url(url):
    """Accept only individual knowledge-base article pages."""
    parsed = urlparse(url)

    return (
        is_allowed_url(url)
        and parsed.path.startswith("/support/solutions/articles/")
    )

def load_json(path, default):
    if not path.exists():
        return default

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        print(f"Warning: Could not read {path}. Using default.")
        return default


def atomic_save_json(path, data):
    """Write to a temporary file before replacing the original."""
    path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = path.with_suffix(".tmp")

    temp_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    temp_path.replace(path)


def save_progress(articles, completed, sitemap_urls):
    atomic_save_json(
        OUTPUT_FILE,
        list(articles.values()),
    )

    atomic_save_json(
        CHECKPOINT_FILE,
        {
            "completed_urls": sorted(completed),
            "sitemap_urls": sorted(sitemap_urls),
            "saved_at": now_iso(),
        },
    )


async def get_with_retries(client, url):
    """Download a URL with retries for temporary errors."""

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = await client.get(url)

            if response.status_code in RETRY_STATUS_CODES:
                if attempt == MAX_RETRIES:
                    response.raise_for_status()

                retry_after = response.headers.get("Retry-After")

                try:
                    wait_time = min(
                        float(retry_after),
                        30,
                    ) if retry_after else RETRY_DELAY_SECONDS * attempt
                except ValueError:
                    wait_time = RETRY_DELAY_SECONDS * attempt

                print(
                    f"Temporary HTTP {response.status_code}. "
                    f"Retry {attempt}/{MAX_RETRIES} in {wait_time}s."
                )

                await asyncio.sleep(wait_time)
                continue

            response.raise_for_status()
            return response

        except (httpx.TimeoutException, httpx.NetworkError) as error:
            if attempt == MAX_RETRIES:
                raise

            wait_time = RETRY_DELAY_SECONDS * attempt

            print(
                f"Network error: {type(error).__name__}. "
                f"Retry {attempt}/{MAX_RETRIES} in {wait_time}s."
            )

            await asyncio.sleep(wait_time)

    raise RuntimeError(f"Could not download {url}")


def local_name(tag):
    """Remove an XML namespace from a tag."""
    return tag.rsplit("}", 1)[-1].lower()


async def read_sitemap(client, sitemap_url, visited=None):
    """Read a sitemap or recursively process a sitemap index."""

    if visited is None:
        visited = set()

    if sitemap_url in visited:
        return {}

    if not is_allowed_url(sitemap_url):
        raise ValueError(f"External sitemap rejected: {sitemap_url}")

    visited.add(sitemap_url)

    print(f"Reading sitemap: {sitemap_url}")

    response = await get_with_retries(client, sitemap_url)

    root = ET.fromstring(response.content)

    root_type = local_name(root.tag)

    if root_type not in ("urlset", "sitemapindex"):
        raise ValueError("Unsupported sitemap XML format.")

    discovered = {}

    if root_type == "sitemapindex":
        child_sitemaps = []

        for element in root.iter():
            if local_name(element.tag) == "loc" and element.text:
                child_url = element.text.strip()

                if is_allowed_url(child_url):
                    child_sitemaps.append(child_url)

        print(f"Found {len(child_sitemaps)} child sitemaps.")

        for child_url in child_sitemaps:
            child_results = await read_sitemap(
                client,
                child_url,
                visited,
            )
            discovered.update(child_results)
            await asyncio.sleep(REQUEST_DELAY_SECONDS)

    elif root_type == "urlset":
        for url_element in root:
            if local_name(url_element.tag) != "url":
                continue

            page_url = None
            lastmod = None
            sitemap_images = []

            for element in url_element:
                tag_name = local_name(element.tag)

                if tag_name == "loc" and element.text:
                    page_url = element.text.strip()

                elif tag_name == "lastmod" and element.text:
                    lastmod = element.text.strip()

                elif tag_name == "image":
                    for image_element in element:
                        if (
                            local_name(image_element.tag) == "loc"
                            and image_element.text
                        ):
                            sitemap_images.append(
                                image_element.text.strip()
                            )

            if page_url and is_article_url(page_url):
                discovered[page_url] = {
                    "lastmod": lastmod,
                    "sitemap_images": sitemap_images,
                }

    return discovered


def clean_text(text):
    cleaned_lines = []
    previous_line = ""

    unwanted_phrases = [
        "what do you need help with?",
        "enter your search term here",
        "solution home",
    ]

    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()

        if not line:
            continue

        if any(
            phrase in line.lower()
            for phrase in unwanted_phrases
        ):
            continue

        if line == previous_line:
            continue

        cleaned_lines.append(line)
        previous_line = line

    return "\n".join(cleaned_lines).strip()


def extract_page(soup, url, sitemap_images=None):
    """Extract article text, headings, and associated image URLs."""

    for element in soup.select(
        "script, style, nav, footer, header, noscript, "
        "iframe, svg, form, button, input, select, textarea"
    ):
        element.decompose()

    for element in soup.select(
        ".breadcrumb, .breadcrumbs, .sidebar, "
        ".cookie-banner, .cookie-notice, .search-box, "
        ".search-form, .pagination, .social-share"
    ):
        element.decompose()

    title = (
        soup.title.get_text(" ", strip=True)
        if soup.title
        else url
    )

    content_region = None

    for selector in CONTENT_SELECTORS:
        candidate = soup.select_one(selector)

        if candidate:
            candidate_text = candidate.get_text(
                "\n", strip=True
            )

            if len(candidate_text) >= 200:
                content_region = candidate
                break

    if content_region is None:
        content_region = soup.body or soup

    headings = []

    for heading in content_region.select("h1, h2, h3"):
        heading_text = heading.get_text(" ", strip=True)

        if heading_text and heading_text not in headings:
            headings.append(heading_text)

    raw_text = content_region.get_text("\n", strip=True)
    content = clean_text(raw_text)

    images = []

    for image in content_region.select("img"):
        image_url = (
            image.get("src")
            or image.get("data-src")
            or image.get("data-lazy-src")
        )

        if not image_url and image.get("srcset"):
            image_url = image.get("srcset").split(",")[0].strip().split(" ")[0]

        if image_url:
            absolute_url = urljoin(url, image_url)

            if urlparse(absolute_url).scheme in ("http", "https"):
                if absolute_url not in images:
                    images.append(absolute_url)

    for image_url in sitemap_images or []:
        if image_url.startswith(("http://", "https://")):
            if image_url not in images:
                images.append(image_url)

    return title, content, headings, images


def should_fetch(url, articles, sitemap_data, now):
    """Decide whether an article needs refreshing."""

    if RECRAWL_ALL or url not in articles:
        return True

    article = articles[url]

    fetched_at = article.get("fetched_at", "")

    try:
        fetched_date = datetime.fromisoformat(
            fetched_at.replace("Z", "+00:00")
        )

        if fetched_date.tzinfo is None:
            fetched_date = fetched_date.replace(
                tzinfo=timezone.utc
            )

        if now - fetched_date >= timedelta(
            days=REFRESH_AFTER_DAYS
        ):
            return True

    except (ValueError, TypeError, AttributeError):
        return True

    # Refresh when the sitemap's last modification date changes.
    sitemap_lastmod = sitemap_data.get("lastmod")
    saved_lastmod = article.get("sitemap_lastmod")

    if sitemap_lastmod and sitemap_lastmod != saved_lastmod:
        return True

    return False


async def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    existing_records = load_json(OUTPUT_FILE, [])

    articles = {
        article["url"]: article
        for article in existing_records
        if isinstance(article, dict) and article.get("url")
    }

    checkpoint = load_json(CHECKPOINT_FILE, {})

    if isinstance(checkpoint, list):
        completed = set(checkpoint)
    elif isinstance(checkpoint, dict):
        completed = set(checkpoint.get("completed_urls", []))
    else:
        completed = set()

    failed_urls = []
    processed = 0
    skipped = 0

    timeout = httpx.Timeout(30.0)

    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=timeout,
        follow_redirects=True,
    ) as client:

        print("Downloading sitemap...")

        sitemap_data = await read_sitemap(
            client,
            SITEMAP_URL,
        )

        sitemap_urls = set(sitemap_data.keys())

        print(f"Found {len(sitemap_urls)} article URLs.")

        if not sitemap_urls:
            raise RuntimeError(
                "No article URLs found. "
                "Existing data has not been deleted."
            )

        now = datetime.now(timezone.utc)

        urls_to_fetch = [
            url
            for url in sorted(sitemap_urls)
            if should_fetch(
                url,
                articles,
                sitemap_data[url],
                now,
            )
        ]

        skipped = len(sitemap_urls) - len(urls_to_fetch)

        print(
            "Mode:",
            "FULL REFRESH" if RECRAWL_ALL else "INCREMENTAL",
        )
        print(f"Articles to download: {len(urls_to_fetch)}")
        print(f"Fresh articles skipped: {skipped}")

        for batch_start in range(0, len(urls_to_fetch), BATCH_SIZE):
            batch = urls_to_fetch[
                batch_start:batch_start + BATCH_SIZE
            ]

            print(
                f"\nProcessing batch "
                f"{batch_start // BATCH_SIZE + 1}"
            )

            for url in batch:
                try:
                    response = await get_with_retries(client, url)

                    soup = BeautifulSoup(
                        response.text,
                        "lxml",
                    )

                    title, content, headings, images = extract_page(
                        soup,
                        url,
                        sitemap_data[url].get("sitemap_images"),
                    )

                    if not content:
                        raise ValueError("Article content is empty.")

                    articles[url] = {
                        "url": url,
                        "title": title,
                        "content": content,
                        "headings": headings,
                        "images": images,
                        "sitemap_lastmod": sitemap_data[url].get(
                            "lastmod"
                        ),
                        "fetched_at": now_iso(),
                    }

                    completed.add(url)
                    processed += 1

                    print(
                        f"Updated: {processed} | "
                        f"Images: {len(images)} | "
                        f"Headings: {len(headings)}"
                    )

                except Exception as error:
                    failed_urls.append(url)
                    print(
                        f"Failed; will retry on next run: "
                        f"{url} - {type(error).__name__}"
                    )

                finally:
                    await asyncio.sleep(REQUEST_DELAY_SECONDS)

            save_progress(
                articles,
                completed,
                sitemap_urls,
            )

            print(
                f"Progress saved: "
                f"{min(batch_start + BATCH_SIZE, len(urls_to_fetch))}"
                f"/{len(urls_to_fetch)}"
            )

        # Remove only URLs no longer present in a successfully read sitemap.
        removed_urls = set(articles.keys()) - sitemap_urls

        for removed_url in removed_urls:
            del articles[removed_url]

        # Preserve existing content for failed article downloads.
        save_progress(
            articles,
            completed,
            sitemap_urls,
        )

    print("\nIngestion finished.")
    print(f"Articles saved: {len(articles)}")
    print(f"URLs skipped (fresh): {skipped}")
    print(f"URLs updated successfully: {processed}")
    print(f"Failed URLs: {len(failed_urls)}")
    print(f"Deleted sitemap entries: {len(removed_urls)}")
    print(f"Articles file: {OUTPUT_FILE.resolve()}")
    print(f"Checkpoint file: {CHECKPOINT_FILE.resolve()}")

    if failed_urls:
        print(
            "\nFailed articles remain available for retry "
            "during the next run."
        )
if __name__ == "__main__":
    asyncio.run(main())
    
