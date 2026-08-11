"""
Service layer for market research.
Fetches business context from DB and delegates to the research agent.
"""

from typing import Dict, Any
from sqlmodel import Session
from models.business import Business
from agents.research_agent import run_market_research
from utils.logger import get_logger

logger = get_logger(__name__)


def execute_research(session: Session, business_id: int) -> Dict[str, Any]:
    """
    Runs the full market research pipeline for a given business.

    1. Fetches business profile from DB
    2. Constructs context for the research agent
    3. Returns structured research results
    """
    business = session.get(Business, business_id)
    if not business:
        raise ValueError(f"Business with id {business_id} not found")

    business_context = {
        "business_id": business.id,
        "business_name": business.name,
        "owner_name": business.owner_name,
        "industry": business.industry or "General",
        "location": business.location or "India",
    }

    logger.info(f"Running market research for business: {business.name} ({business.industry}, {business.location})")

    result = run_market_research(business_context)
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
        # If custom queries provided, bypass query generation and go straight to scraping
        from utils.research_scraper import run_scraper
        from utils.llm import generate_content
        from agents.research_agent import RESEARCH_ANALYSIS_PROMPT
        import json

        scraped_data = run_scraper(custom_queries, max_results_per_query=5, max_articles_to_read=3)

        analysis_input = {
            "business": business_context,
            "scraped_data": scraped_data["search_results"],
            "total_sources": scraped_data["total_sources_scraped"],
        }

        result = generate_content(RESEARCH_ANALYSIS_PROMPT, json.dumps(analysis_input, indent=2, default=str), task_type="heavy_text")

        if not result or "error" in result:
            from agents.research_agent import _get_fallback_research
            return _get_fallback_research(business_context)

        result["queries_used"] = custom_queries
        result["sources_scraped"] = scraped_data["total_sources_scraped"]
        result["scraping_errors"] = scraped_data.get("errors", [])
        return result

    return run_market_research(business_context)
