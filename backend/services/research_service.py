from typing import Dict, Any
from sqlmodel import Session
from models.business import Business
from agents.research_agent import run_market_research
from utils.logger import get_logger

logger = get_logger(__name__)


def execute_research(session: Session, business_id: int) -> Dict[str, Any]:
    """
    Runs the full market research pipeline for a given business.

    Research is about an industry+location, not a specific person, so results
    are cached for a day and shared across businesses in the same segment.
    One grocery shop's research serves every grocery shop — quota cost
    approaches zero as the user base grows.
    """
    from services.ai_cache import make_key, cache_get, single_flight

    business = session.get(Business, business_id)
    if not business:
        raise ValueError(f"Business with id {business_id} not found")

    industry = business.industry or "General"
    location = business.city or business.location or "India"

    key = make_key("research", day_bucket(24), industry.lower().strip(), location.lower().strip())
    cached = cache_get(None, key, allow_stale=True)
    if cached is not None:
        return cached

    business_context = {
        "industry": industry,
        "location": location,
        "business_type": business.business_type or industry,
    }

    logger.info(f"Running market research for segment: {industry} / {location}")

    result = single_flight(key, lambda: run_market_research(business_context),
                           wait_timeout=150)
    return result


def execute_custom_research(business_name: str, industry: str, location: str = "India", custom_queries=None) -> Dict[str, Any]:
    """
    Runs market research with custom parameters (no DB lookup needed).
    """
    business_context = {
        "business_name": business_name,
        "industry": industry,
        "location": location,
    }

    if custom_queries:
        # Explicit queries bypass the shared segment cache; short TTL still
        # protects against double-clicks and refresh storms.
        from services.ai_cache import make_key, cache_get, single_flight
        from utils.research_scraper import run_scraper
        from utils.llm import generate_content
        from agents.research_agent import RESEARCH_ANALYSIS_PROMPT
        import json

        key = make_key("research_custom", day_bucket(6), sorted(custom_queries),
                       industry.lower().strip(), location.lower().strip())
        cached = cache_get(None, key, allow_stale=True)
        if cached is not None:
            return cached

        def produce():
            scraped_data = run_scraper(custom_queries, max_results_per_query=5, max_articles_to_read=3)

            analysis_input = {
                "business": business_context,
                "scraped_data": scraped_data["search_results"],
                "total_sources": scraped_data["total_sources_scraped"],
            }

            result = generate_content(RESEARCH_ANALYSIS_PROMPT, json.dumps(analysis_input, indent=2, default=str), task_type="heavy_text")

            if not result or "error" in result:
                from agents.research_agent import _get_fallback_research
                result = _get_fallback_research(business_context)

            result["queries_used"] = custom_queries
            result["sources_scraped"] = scraped_data["total_sources_scraped"]
            result["scraping_errors"] = scraped_data.get("errors", [])
            return result

        return single_flight(key, produce, wait_timeout=150)

    return run_market_research(business_context)
