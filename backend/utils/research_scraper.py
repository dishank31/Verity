"""
Playwright-based web scraper for market research.
Scrapes Google Search results and follows top links to extract article content.
"""

import asyncio
import random
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from utils.logger import get_logger

logger = get_logger(__name__)

# User agents to rotate for stealth
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
]

# Max characters to extract from a single page
MAX_ARTICLE_CHARS = 3000
# Max total characters across all articles (to stay within LLM context limits)
MAX_TOTAL_CHARS = 15000


async def _scrape_google_search(page, query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """
    Scrapes Google Search results for a given query.
    Returns list of {title, snippet, url}.
    """
    results = []
    search_url = f"https://www.google.com/search?q={query}&hl=en&gl=in&num={max_results + 3}"

    try:
        await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
        # Small delay to let results render
        await asyncio.sleep(random.uniform(1.0, 2.0))

        content = await page.content()
        soup = BeautifulSoup(content, "lxml")

        # Google search result containers
        for g in soup.select("div.g, div[data-ved]"):
            title_el = g.select_one("h3")
            snippet_el = g.select_one("div[data-sncf], span.st, div.VwiC3b, div[style='-webkit-line-clamp:2']")
            link_el = g.select_one("a[href^='http']")

            if title_el and link_el:
                href = link_el.get("href", "")
                # Skip Google's own links, ads, etc.
                if "google.com" in href or "youtube.com" in href:
                    continue

                results.append({
                    "title": title_el.get_text(strip=True),
                    "snippet": snippet_el.get_text(strip=True) if snippet_el else "",
                    "url": href,
                })

            if len(results) >= max_results:
                break

    except Exception as e:
        logger.warning(f"Google search scrape failed for query '{query}': {e}")

    return results


async def _scrape_article_content(page, url: str) -> Optional[str]:
    """
    Navigates to a URL and extracts the main article text content.
    Returns cleaned text or None on failure.
    """
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=12000)
        await asyncio.sleep(random.uniform(0.5, 1.5))

        content = await page.content()
        soup = BeautifulSoup(content, "lxml")

        # Remove unwanted elements
        for tag in soup.select("script, style, nav, header, footer, aside, iframe, form, .ad, .sidebar, .menu, .nav"):
            tag.decompose()

        # Try to find main content area
        main_content = (
            soup.select_one("article")
            or soup.select_one("main")
            or soup.select_one("[role='main']")
            or soup.select_one(".content, .post-content, .article-body, .entry-content")
            or soup.body
        )

        if not main_content:
            return None

        # Extract text from paragraphs for cleaner output
        paragraphs = main_content.find_all("p")
        if paragraphs:
            text = "\n".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 30)
        else:
            text = main_content.get_text(separator="\n", strip=True)

        # Truncate to max chars
        if len(text) > MAX_ARTICLE_CHARS:
            text = text[:MAX_ARTICLE_CHARS] + "..."

        return text if len(text) > 100 else None  # Skip very short extractions

    except Exception as e:
        logger.warning(f"Article scrape failed for {url}: {e}")
        return None


async def scrape_research_data(
    queries: List[str],
    max_results_per_query: int = 5,
    max_articles_to_read: int = 3,
) -> Dict[str, Any]:
    """
    Main scraping function. Takes a list of search queries, scrapes Google,
    follows top links, and returns all collected data.

    Returns:
        {
            "search_results": [
                {
                    "query": "...",
                    "results": [{"title", "snippet", "url", "article_text"}, ...]
                }
            ],
            "total_sources_scraped": int,
            "errors": [str]
        }
    """
    from playwright.async_api import async_playwright

    all_results = []
    errors = []
    total_scraped = 0
    total_chars = 0

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )

            context = await browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1280, "height": 720},
                locale="en-IN",
                timezone_id="Asia/Kolkata",
            )

            page = await context.new_page()

            for query in queries:
                logger.info(f"Searching: {query}")
                search_results = await _scrape_google_search(page, query, max_results_per_query)

                query_data = {
                    "query": query,
                    "results": [],
                }

                articles_read = 0
                for result in search_results:
                    entry = {
                        "title": result["title"],
                        "snippet": result["snippet"],
                        "url": result["url"],
                        "article_text": None,
                    }

                    # Read full article for top N results (if within budget)
                    if articles_read < max_articles_to_read and total_chars < MAX_TOTAL_CHARS:
                        logger.info(f"  Reading article: {result['url'][:80]}...")
                        article_text = await _scrape_article_content(page, result["url"])
                        if article_text:
                            entry["article_text"] = article_text
                            total_chars += len(article_text)
                            articles_read += 1
                            total_scraped += 1

                    query_data["results"].append(entry)

                all_results.append(query_data)

                # Delay between queries to avoid rate limiting
                await asyncio.sleep(random.uniform(2.0, 4.0))

            await browser.close()

    except Exception as e:
        error_msg = f"Playwright scraping error: {e}"
        logger.error(error_msg)
        errors.append(error_msg)

    return {
        "search_results": all_results,
        "total_sources_scraped": total_scraped,
        "errors": errors,
    }


def run_scraper(queries: List[str], **kwargs) -> Dict[str, Any]:
    """
    Synchronous wrapper for the async scraper.
    Call this from FastAPI sync endpoints or agents.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If called from within an already-running loop (e.g. FastAPI)
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                result = pool.submit(
                    asyncio.run, scrape_research_data(queries, **kwargs)
                ).result()
            return result
        else:
            return loop.run_until_complete(scrape_research_data(queries, **kwargs))
    except RuntimeError:
        return asyncio.run(scrape_research_data(queries, **kwargs))
