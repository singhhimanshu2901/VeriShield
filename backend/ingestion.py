"""
ingestion.py
------------
Module 1: Ingestion Layer.

Responsible for collecting PUBLIC, PERMITTED profile artifacts from a given
profile URL: page metadata, Open Graph tags, bio text, handle extraction,
and avatar image bytes.
"""

import re
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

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
    fetch_status: str = "ok"  # "ok" | "not_found" | "blocked" | "error"


def extract_handle_from_url(url: str) -> str:
    """Extract the profile username/handle cleanly from any social media URL."""
    parsed = urlparse(url)
    path_parts = [p for p in parsed.path.split("/") if p]
    if not path_parts:
        return parsed.netloc
    # LinkedIn URLs look like /in/<handle>/
    if path_parts[0].lower() == "in" and len(path_parts) > 1:
        return path_parts[1].lstrip("@")
    return path_parts[-1].lstrip("@")


def _extract_open_graph(soup: BeautifulSoup) -> dict:
    """Pull standard Open Graph meta tags used to describe a shared page."""
    tags = {}
    for meta in soup.find_all("meta"):
        prop = meta.get("property", "")
        if prop.startswith("og:"):
            tags[prop] = meta.get("content", "")
    return tags


def _parse_counts_from_text(text: str) -> tuple[Optional[int], Optional[int], Optional[int]]:
    """Best-effort extraction of followers/following/posts from meta description."""
    if not text:
        return None, None, None

    def _to_int(val: str) -> Optional[int]:
        val = val.replace(",", "").strip().upper()
        mult = 1
        if val.endswith("K"):
            mult = 1_000
            val = val[:-1]
        elif val.endswith("M"):
            mult = 1_000_000
            val = val[:-1]
        elif val.endswith("B"):
            mult = 1_000_000_000
            val = val[:-1]
        try:
            return int(float(val) * mult)
        except ValueError:
            return None

    followers = re.search(r"([\d.,]+[KMBkmb]?)\s+Followers", text)
    following = re.search(r"([\d.,]+[KMBkmb]?)\s+Following", text)
    posts = re.search(r"([\d.,]+[KMBkmb]?)\s+Posts", text)

    return (
        _to_int(followers.group(1)) if followers else None,
        _to_int(following.group(1)) if following else None,
        _to_int(posts.group(1)) if posts else None,
    )


def fetch_profile_html(url: str) -> tuple[str, str]:
    """
    Load a public profile page with a plain HTTP GET request.
    Returns (html_text, fetch_status).
    """
    try:
        with httpx.Client(
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
            headers={"User-Agent": settings.USER_AGENT},
            follow_redirects=True,
        ) as client:
            resp = client.get(url)
            if resp.status_code == 404:
                return "", "not_found"
            if resp.status_code in (401, 403, 429):
                return "", "blocked"
            resp.raise_for_status()
            html = resp.text
            lowered = html.lower()
            if "page not found" in lowered or "sorry, this page isn't available" in lowered:
                return html, "not_found"
            if "login" in lowered and ("sign up" in lowered or "log in" in lowered) and len(html) < 20000:
                return html, "blocked"
            return html, "ok"
    except Exception:
        return "", "error"


def fetch_avatar_bytes(avatar_url: str) -> Optional[bytes]:
    """Download avatar image bytes for later lightweight feature extraction."""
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
    Always extracts handle from URL even if the platform blocks scraping,
    so downstream risk features remain profile-specific.
    """
    handle = extract_handle_from_url(url)
    html, fetch_status = fetch_profile_html(url)

    soup = BeautifulSoup(html, "html.parser") if html else None
    og_tags = _extract_open_graph(soup) if soup else {}
    title = soup.title.string.strip() if soup and soup.title and soup.title.string else None

    description = None
    if soup:
        description_tag = soup.find("meta", attrs={"name": "description"})
        description = description_tag.get("content") if description_tag else og_tags.get("og:description")

    avatar_url = og_tags.get("og:image")
    followers, following, posts = _parse_counts_from_text(description or "")

    profile = RawProfile(
        url=url,
        handle=handle,
        title=title or f"@{handle}",
        description=description,
        bio=description,
        followers=followers,
        following=following,
        posts=posts,
        avatar_url=avatar_url,
        og_tags=og_tags,
        raw_html_snippet=(html or "")[:2000],
        fetch_status=fetch_status,
    )

    profile.avatar_bytes = fetch_avatar_bytes(avatar_url) if avatar_url else None
    return profile