"""Schemas for personal cabinet responses."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SessionSummary(BaseModel):
    session_id: str
    status: str
    created_at: datetime
    sites_count: int
    progress: int


class SiteItem(BaseModel):
    site_id: int
    session_id: str
    variant_number: int
    preview_hash: str
    is_selected: bool
    created_at: datetime


class SubscriptionStatus(BaseModel):
    has_active_hosting: bool
    active_domains: list[str]
