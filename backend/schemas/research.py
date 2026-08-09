from typing import List, Dict, Any, Optional
from pydantic import BaseModel


class MarketInsight(BaseModel):
    category: str  # "trend" | "opportunity" | "threat" | "regulation" | "scheme"
    title: str
    summary: str
    relevance: str  # "high" | "medium" | "low"
    source_url: Optional[str] = ""
    actionable_suggestion: str


class ResearchResponse(BaseModel):
    market_insights: List[MarketInsight]
    industry_outlook: str
    key_competitors: List[str]
    recommended_actions: List[str]
    queries_used: List[str] = []
    sources_scraped: int = 0
    scraping_errors: List[str] = []


class CustomResearchRequest(BaseModel):
    business_name: str
    industry: str
    location: str = "India"
    custom_queries: Optional[List[str]] = None
