"""Pydantic data models for SEOwizard analysis results (v2)."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class Issue(BaseModel):
    """A single finding on a page."""
    severity: str  # "critical" | "major" | "minor" | "info"
    category: str  # "seo" | "design" | "friction" | "performance" | "accessibility" | "security"
    title: str
    description: str
    location: Optional[str] = None
    fix: str


class Recommendation(BaseModel):
    """A prioritized, site-wide recommendation."""
    priority: int = 1  # 1 = do first
    category: str = "seo"
    impact: str = "medium"  # high | medium | low
    effort: str = "low"  # low | medium | high
    text: str
    pages_affected: int = 0
    example_url: Optional[str] = None


class PageResult(BaseModel):
    """Analysis result for a single page."""
    url: str
    status_code: int
    load_time_ms: int
    word_count: int
    seo_score: int
    design_score: int
    # v2 scores (default sensibly for any legacy payloads)
    performance_score: int = 100
    friction_score: int = 100  # 100 = frictionless / conversion-ready
    accessibility_score: int = 100
    title: Optional[str] = None
    meta_description: Optional[str] = None
    h1_count: int = 0
    images_without_alt: int = 0
    internal_links: int = 0
    external_links: int = 0
    issues: List[Issue] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    friction_points: List[str] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)


class SiteReport(BaseModel):
    """Aggregated report for an entire site."""
    job_id: str
    site_url: str
    crawled_at: str
    total_pages: int
    pages: List[PageResult] = Field(default_factory=list)

    overall_seo_score: int = 0
    overall_design_score: int = 0
    overall_performance_score: int = 0
    overall_friction_score: int = 0  # conversion readiness
    overall_accessibility_score: int = 0
    overall_score: int = 0

    summary: List[str] = Field(default_factory=list)
    top_suggestions: List[str] = Field(default_factory=list)
    top_friction_points: List[str] = Field(default_factory=list)
    issues_by_category: Dict[str, int] = Field(default_factory=dict)
    issues_by_severity: Dict[str, int] = Field(default_factory=dict)
    rating_explanation: Dict[str, str] = Field(default_factory=dict)

    # v2 rich analytics (all optional / backward compatible)
    version: str = "2.0.0"
    metrics: Dict[str, Any] = Field(default_factory=dict)
    charts: Dict[str, Any] = Field(default_factory=dict)
    recommendations: List[Recommendation] = Field(default_factory=list)
    duplicates: Dict[str, Any] = Field(default_factory=dict)
    slowest_pages: List[str] = Field(default_factory=list)
    best_pages: List[str] = Field(default_factory=list)
    worst_pages: List[str] = Field(default_factory=list)
    top_issues: List[Dict[str, Any]] = Field(default_factory=list)
    top_external_domains: List[Dict[str, Any]] = Field(default_factory=list)
    ecommerce: Dict[str, Any] = Field(default_factory=dict)
