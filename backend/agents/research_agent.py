"""
Research Agent: Generates search queries from business context,
then analyzes scraped web data to produce structured market insights.
"""

import json
from typing import Dict, Any, List
from utils.llm import generate_content, generate_validated_content
from utils.research_scraper import run_scraper
from utils.logger import get_logger
from schemas.ai_outputs import ResearchQueriesResponse, ResearchAnalysisResponse

logger = get_logger(__name__)

QUERY_GENERATION_PROMPT = """
You are a market research strategist for Indian MSMEs.
Given a business profile, generate targeted Google search queries to find:
1. Industry trends and market outlook
2. Government schemes (MSME, MUDRA, Startup India, state-specific)
3. Competitor landscape and pricing intelligence
4. Regulatory/compliance updates (GST, labor laws, etc.)

Input: Business context JSON.
Output: STRICT JSON:
{
  "queries": ["string", "string", "string", "string"]
}

Rules:
- Generate exactly 4 search queries.
- Make queries specific to the business's industry, location, and products/services.
- Include "India" or the state/city in queries for local relevance.
- Keep queries concise (5-10 words each).
- Return ONLY JSON.
"""

RESEARCH_ANALYSIS_PROMPT = """
You are an expert business intelligence analyst for Indian MSMEs.
You will receive scraped web data from multiple sources about a specific business's industry and market.

Analyze ALL the scraped content and produce actionable insights.

Input: Business context + scraped web data.
Output: STRICT JSON:
{
  "market_insights": [
    {
      "category": "trend" | "opportunity" | "threat" | "regulation" | "scheme",
      "title": "string (short, clear title)",
      "summary": "string (2-3 sentences explaining the insight)",
      "relevance": "high" | "medium" | "low",
      "source_url": "string (URL where this info was found, or empty)",
      "actionable_suggestion": "string (what the business owner should do)"
    }
  ],
  "industry_outlook": "string (2-3 sentence overall outlook for this industry)",
  "key_competitors": ["string (competitor or competing product names found)"],
  "recommended_actions": ["string (top 3-5 things the owner should do based on research)"]
}

Rules:
- Generate 4-8 market insights across different categories.
- Be specific and actionable — this is for a real small business owner.
- DO NOT invent information — only use what's in the scraped data.
- If data is sparse, say so honestly rather than fabricating insights.
- Prioritize government schemes and regulations that directly affect MSMEs.
- Return ONLY JSON.
"""


def _generate_search_queries(business_context: Dict) -> List[str]:
    """
    Uses validated LLM output to generate targeted search queries based on business profile.
    """
    result = generate_validated_content(
        QUERY_GENERATION_PROMPT,
        json.dumps(business_context, indent=2),
        ResearchQueriesResponse,
        task_type="parsing",
        generator_fn=generate_content,
    )

    if result and "queries" in result and "error" not in result:
        logger.info(f"Generated {len(result['queries'])} search queries")
        return result["queries"]

    # Fallback: generate generic queries from business data
    industry = business_context.get("industry", "business")
    location = business_context.get("location", "India")
    name = business_context.get("business_name", "")

    logger.warning("LLM query generation failed, using fallback queries")
    return [
        f"{industry} market trends India 2025",
        f"MSME government schemes {location} {industry}",
        f"{industry} competitors {location}",
        f"GST compliance {industry} India latest",
    ]


def run_market_research(business_context: Dict) -> Dict[str, Any]:
    """
    Full research pipeline:
    1. Generate search queries from business context
    2. Scrape the web using Playwright
    3. Analyze scraped data with Gemini
    4. Return structured insights

    Args:
        business_context: Dict with business_name, industry, location, etc.

    Returns:
        Structured research results with market_insights, industry_outlook, etc.
    """
    logger.info(f"Starting market research for: {business_context.get('business_name', 'Unknown')}")

    # Step 1: Generate search queries
    queries = _generate_search_queries(business_context)
    logger.info(f"Search queries: {queries}")

    # Step 2: Scrape the web
    scraped_data = run_scraper(queries, max_results_per_query=5, max_articles_to_read=3)

    if scraped_data.get("errors"):
        logger.warning(f"Scraping had errors: {scraped_data['errors']}")

    # Step 3: Prepare context for analysis
    # Combine business context with scraped data for LLM analysis
    analysis_input = {
        "business": business_context,
        "scraped_data": scraped_data["search_results"],
        "total_sources": scraped_data["total_sources_scraped"],
    }

    # Step 4: Analyze with LLM + validate
    logger.info(f"Analyzing {scraped_data['total_sources_scraped']} scraped sources with LLM...")
    result = generate_validated_content(
        RESEARCH_ANALYSIS_PROMPT,
        json.dumps(analysis_input, indent=2, default=str),
        ResearchAnalysisResponse,
        task_type="heavy_text",
        generator_fn=generate_content,
    )

    if not result or "error" in result:
        logger.error(f"Research analysis failed: {result}. Using fallback data.")
        return _get_fallback_research(business_context)

    # Attach metadata
    result["queries_used"] = queries
    result["sources_scraped"] = scraped_data["total_sources_scraped"]
    result["scraping_errors"] = scraped_data.get("errors", [])

    return result


def _get_fallback_research(business_context: Dict) -> Dict[str, Any]:
    """
    Fallback mock data when scraping or analysis fails.
    """
    industry = business_context.get("industry", "Technology")
    location = business_context.get("location", "India")

    return {
        "market_insights": [
            {
                "category": "trend",
                "title": f"{industry} Sector Growth in India",
                "summary": f"The {industry.lower()} sector in India continues to show strong growth momentum, driven by digital transformation and increased enterprise spending.",
                "relevance": "high",
                "source_url": "",
                "actionable_suggestion": f"Position your services to capitalize on the growing demand for {industry.lower()} solutions in {location}."
            },
            {
                "category": "scheme",
                "title": "MSME Registration Benefits",
                "summary": "Udyam Registration provides MSMEs with access to priority sector lending, lower interest rates, and government tender preferences.",
                "relevance": "high",
                "source_url": "https://udyamregistration.gov.in",
                "actionable_suggestion": "Ensure your Udyam registration is active to access subsidized credit and government procurement benefits."
            },
            {
                "category": "opportunity",
                "title": "Digital Payment Adoption",
                "summary": "UPI transactions have crossed 10 billion monthly. Businesses integrating digital payments see 20-30% higher customer retention.",
                "relevance": "medium",
                "source_url": "",
                "actionable_suggestion": "Offer multiple digital payment options to improve customer convenience and cash flow speed."
            },
            {
                "category": "regulation",
                "title": "GST Compliance Updates",
                "summary": "Recent GST amendments require MSMEs to file monthly returns electronically. Non-compliance penalties have been increased.",
                "relevance": "high",
                "source_url": "",
                "actionable_suggestion": "Verify your GST filing schedule and consider automating invoice reconciliation."
            },
            {
                "category": "threat",
                "title": "Rising Input Costs",
                "summary": "Raw material and operational costs have increased 8-12% year-over-year, squeezing margins for small businesses.",
                "relevance": "medium",
                "source_url": "",
                "actionable_suggestion": "Review vendor contracts and explore bulk purchasing or alternative suppliers to manage costs."
            }
        ],
        "industry_outlook": f"The {industry.lower()} industry in {location} shows positive growth potential, though rising costs and increased competition require strategic positioning. Government support through MSME schemes provides a cushion for well-prepared businesses.",
        "key_competitors": ["Unable to determine specific competitors — research data unavailable."],
        "recommended_actions": [
            "Ensure Udyam MSME registration is current",
            f"Monitor {industry.lower()} market trends quarterly",
            "Explore government subsidies and credit schemes",
            "Diversify client base to reduce concentration risk",
            "Invest in digital presence to capture online demand"
        ],
        "queries_used": [],
        "sources_scraped": 0,
        "scraping_errors": ["Fallback data used — scraping or analysis was unavailable."],
    }
