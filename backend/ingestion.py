"""
ingestion.py
------------
Module 1: Ingestion Layer.

Responsible for collecting PUBLIC, PERMITTED profile artifacts from a given
profile URL: page DOM/metadata, Open Graph tags, bio text, follower/following
counts (where visible), and the avatar image bytes.

IMPORTANT (responsible-use note):
This module intentionally does NOT attempt to bypass logins, CAPTCHAs, rate
limits, or any anti-bot / security control. It only reads what a normal
browser would see on a public page. Only use this on profiles/platforms you
are authorized to audit and in compliance with the platform's terms of
service, robots policy, and applicable law.
"""

from dataclasses import dataclass, field
from typing import Optional
import httpx
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from config import settings


@dataclass
class RawProfile:
    url: str
    title: Optional[str] = None
    description: Optional[str] = None
    handle: Optional[str] = None
    bio: Optional[str] = None
    followers: Optional[int] = None
    following: Optional[int] = None
    posts: Optional[int] = None
    avatar_url: Optional[str] = None
    avatar_bytes: Optional[bytes] = None
    og_tags: dict = field(default_factory=dict)
    raw_html_snippet: Optional[str] = None


def _extract_open_graph(soup: BeautifulSoup) -> dict:
    """Pull standard Open Graph meta tags used to describe a shared page."""
    tags = {}
    for meta in soup.find_all("meta"):
        prop = meta.get("property", "")
        if prop.startswith("og:"):
            tags[prop] = meta.get("content", "")
    return tags


def fetch_profile_html(url: str) -> str:
    """
    Load a public profile page with a real browser engine (Playwright) so
    that JavaScript-rendered content is captured, then return the rendered
    HTML. Falls back to a plain HTTPX GET if browser automation is
    unavailable in the current environment.
    """
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(user_agent=settings.USER_AGENT)
            page.goto(url, timeout=settings.REQUEST_TIMEOUT_SECONDS * 1000)
            html = page.content()
            browser.close()
            return html
    except Exception:
        # Fallback: simple HTTP GET (no JS rendering)
        with httpx.Client(
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
            headers={"User-Agent": settings.USER_AGENT},
            follow_redirects=True,
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.text


def fetch_avatar_bytes(avatar_url: str) -> Optional[bytes]:
    """Download avatar image bytes for later vision-based feature extraction."""
    if not avatar_url:
        return None
    try:
        with httpx.Client(
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
            headers={"User-Agent": settings.USER_AGENT},
            follow_redirects=True,
        ) as client:
            resp = client.get(avatar_url)
            resp.raise_for_status()
            return resp.content
    except Exception:
        return None


def ingest_profile(url: str) -> RawProfile:
    """
    Main entry point for Module 1.
    Fetches the page, parses generic metadata (title, description, OG tags,
    avatar), and returns a structured RawProfile object.

    NOTE: Selector logic here is intentionally generic (title/meta tags),
    since different platforms structure their DOM differently. For a
    specific platform, extend `_extract_open_graph` / add platform-specific
    parsing rules.
    """
    html = fetch_profile_html(url)
    soup = BeautifulSoup(html, "html.parser")

    og_tags = _extract_open_graph(soup)
    title = soup.title.string.strip() if soup.title and soup.title.string else None
    description_tag = soup.find("meta", attrs={"name": "description"})
    description = description_tag.get("content") if description_tag else og_tags.get("og:description")
    avatar_url = og_tags.get("og:image")

    profile = RawProfile(
        url=url,
        title=title,
        description=description,
        bio=description,
        avatar_url=avatar_url,
        og_tags=og_tags,
        raw_html_snippet=html[:2000],
    )

    profile.avatar_bytes = fetch_avatar_bytes(avatar_url) if avatar_url else None
    return profile
