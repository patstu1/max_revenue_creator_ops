import hashlib
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone

import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.provider_registry import get_provider_config
from app.services.trend_score_engine import (
    calculate_buyer_intent_score,
    calculate_freshness_score,
    calculate_velocity_score,
    generate_normalized_hash,
)

logger = structlog.get_logger()


class TrendSourceAdapter(ABC):
    platform: str = ""

    @abstractmethod
    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        ...

    def _normalize_item(self, raw: dict) -> dict:
        return {
            "platform": self.platform,
            "source_name": raw.get("source_name", self.platform),
            "trend_topic": raw.get("trend_topic"),
            "keyword": raw.get("keyword"),
            "source_url": raw.get("source_url"),
            "title": raw.get("title"),
            "caption_text": raw.get("caption_text"),
            "hook_guess": raw.get("hook_guess"),
            "engagement_estimate": raw.get("engagement_estimate", 0),
            "media_type": raw.get("media_type", "video"),
            "niche_guess": raw.get("niche_guess"),
            "detected_at": raw.get("detected_at", datetime.now(timezone.utc)),
            "raw_payload": raw.get("raw_payload", {}),
            "normalized_hash": generate_normalized_hash(
                self.platform, raw.get("title"), raw.get("source_url")
            ),
        }


class XTrendAdapter(TrendSourceAdapter):
    platform = "x"

    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        config = await get_provider_config(session, "x_api")
        bearer_token = config.get("bearer_token")
        if not bearer_token:
            logger.warning("x_api_not_configured")
            return []

        items = []
        search_terms = keywords or ["trending", "viral"]

        async with httpx.AsyncClient(timeout=30.0) as client:
            for term in search_terms[:5]:
                try:
                    response = await client.get(
                        "https://api.twitter.com/2/tweets/search/recent",
                        headers={"Authorization": f"Bearer {bearer_token}"},
                        params={
                            "query": f"{term} -is:retweet lang:en",
                            "max_results": min(limit, 100),
                            "tweet.fields": "public_metrics,created_at,entities",
                        },
                    )
                    response.raise_for_status()
                    data = response.json()

                    for tweet in data.get("data", []):
                        metrics = tweet.get("public_metrics", {})
                        engagement = (
                            metrics.get("like_count", 0)
                            + metrics.get("retweet_count", 0) * 3
                            + metrics.get("reply_count", 0) * 2
                        )
                        raw = {
                            "title": tweet.get("text", "")[:200],
                            "caption_text": tweet.get("text"),
                            "source_url": f"https://x.com/i/status/{tweet['id']}",
                            "trend_topic": term,
                            "keyword": term,
                            "engagement_estimate": engagement,
                            "media_type": "text",
                            "detected_at": datetime.now(timezone.utc),
                            "raw_payload": tweet,
                        }
                        items.append(self._normalize_item(raw))

                except httpx.HTTPStatusError as e:
                    logger.error("x_api_error", status=e.response.status_code, term=term)
                except Exception as e:
                    logger.error("x_adapter_error", error=str(e), term=term)

        return items[:limit]


class YouTubeShortsAdapter(TrendSourceAdapter):
    platform = "youtube_shorts"

    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        config = await get_provider_config(session, "youtube_api")
        api_key = config.get("api_key")
        if not api_key:
            logger.warning("youtube_api_not_configured")
            return []

        items = []
        search_terms = keywords or ["shorts", "trending"]

        async with httpx.AsyncClient(timeout=30.0) as client:
            for term in search_terms[:5]:
                try:
                    response = await client.get(
                        "https://www.googleapis.com/youtube/v3/search",
                        params={
                            "part": "snippet",
                            "q": f"{term} #shorts",
                            "type": "video",
                            "order": "viewCount",
                            "maxResults": min(limit, 50),
                            "videoDuration": "short",
                            "key": api_key,
                        },
                    )
                    response.raise_for_status()
                    data = response.json()

                    video_ids = [
                        item["id"]["videoId"]
                        for item in data.get("items", [])
                        if "videoId" in item.get("id", {})
                    ]

                    if video_ids:
                        stats_resp = await client.get(
                            "https://www.googleapis.com/youtube/v3/videos",
                            params={
                                "part": "statistics,contentDetails",
                                "id": ",".join(video_ids),
                                "key": api_key,
                            },
                        )
                        stats_resp.raise_for_status()
                        stats_data = {
                            v["id"]: v.get("statistics", {})
                            for v in stats_resp.json().get("items", [])
                        }
                    else:
                        stats_data = {}

                    for item in data.get("items", []):
                        video_id = item.get("id", {}).get("videoId")
                        if not video_id:
                            continue
                        snippet = item.get("snippet", {})
                        stats = stats_data.get(video_id, {})
                        views = int(stats.get("viewCount", 0))

                        raw = {
                            "title": snippet.get("title", ""),
                            "caption_text": snippet.get("description", ""),
                            "source_url": f"https://youtube.com/shorts/{video_id}",
                            "trend_topic": term,
                            "keyword": term,
                            "engagement_estimate": views,
                            "media_type": "video",
                            "detected_at": datetime.now(timezone.utc),
                            "hook_guess": snippet.get("title", "")[:100],
                            "raw_payload": {"snippet": snippet, "stats": stats},
                        }
                        items.append(self._normalize_item(raw))

                except httpx.HTTPStatusError as e:
                    logger.error("youtube_api_error", status=e.response.status_code, term=term)
                except Exception as e:
                    logger.error("youtube_adapter_error", error=str(e), term=term)

        return items[:limit]


class PinterestTrendAdapter(TrendSourceAdapter):
    platform = "pinterest"

    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        config = await get_provider_config(session, "pinterest_api")
        access_token = config.get("access_token")
        if not access_token:
            logger.warning("pinterest_api_not_configured")
            return []

        items = []
        search_terms = keywords or ["trending"]

        async with httpx.AsyncClient(timeout=30.0) as client:
            for term in search_terms[:5]:
                try:
                    response = await client.get(
                        "https://api.pinterest.com/v5/search/pins",
                        headers={"Authorization": f"Bearer {access_token}"},
                        params={"query": term, "page_size": min(limit, 25)},
                    )
                    response.raise_for_status()
                    data = response.json()

                    for pin in data.get("items", []):
                        raw = {
                            "title": pin.get("title") or pin.get("description", "")[:200],
                            "caption_text": pin.get("description"),
                            "source_url": pin.get("link") or f"https://pinterest.com/pin/{pin.get('id', '')}",
                            "trend_topic": term,
                            "keyword": term,
                            "engagement_estimate": 0,
                            "media_type": "image" if not pin.get("is_video") else "video",
                            "detected_at": datetime.now(timezone.utc),
                            "raw_payload": pin,
                        }
                        items.append(self._normalize_item(raw))

                except httpx.HTTPStatusError as e:
                    logger.error("pinterest_api_error", status=e.response.status_code, term=term)
                except Exception as e:
                    logger.error("pinterest_adapter_error", error=str(e), term=term)

        return items[:limit]


class GoogleTrendsAdapter(TrendSourceAdapter):
    platform = "google_trends"

    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        items = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.get(
                    "https://trends.google.com/trends/trendingsearches/daily/rss",
                    params={"geo": "US"},
                    headers={"User-Agent": "CreatorOps/1.0"},
                )
                response.raise_for_status()

                from xml.etree import ElementTree
                root = ElementTree.fromstring(response.text)
                ns = {"ht": "https://trends.google.com/trends/trendingsearches/daily"}

                for item in root.findall(".//item"):
                    title = item.findtext("title", "")
                    traffic = item.findtext("ht:approx_traffic", "0", ns)
                    traffic_num = int(traffic.replace("+", "").replace(",", "")) if traffic else 0
                    link = item.findtext("link", "")
                    description = item.findtext("description", "")

                    raw = {
                        "title": title,
                        "caption_text": description,
                        "source_url": link,
                        "trend_topic": title,
                        "keyword": title,
                        "engagement_estimate": traffic_num,
                        "media_type": "search",
                        "detected_at": datetime.now(timezone.utc),
                        "raw_payload": {"traffic": traffic, "link": link},
                    }
                    items.append(self._normalize_item(raw))

            except Exception as e:
                logger.error("google_trends_error", error=str(e))

        if keywords:
            for kw in keywords[:10]:
                try:
                    response = await client.get(
                        "https://trends.google.com/trends/api/realtimetrends",
                        params={"hl": "en-US", "tz": "-420", "cat": "all", "fi": "0", "fs": "0", "geo": "US", "ri": "300", "rs": "20", "sort": "0"},
                        headers={"User-Agent": "CreatorOps/1.0"},
                    )
                except Exception:
                    pass

        return items[:limit]


class ManualSourceAdapter(TrendSourceAdapter):
    platform = "manual"

    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        return []

    def ingest_manual(self, data: dict) -> dict:
        raw = {
            "title": data.get("title", ""),
            "caption_text": data.get("caption_text", ""),
            "source_url": data.get("source_url", ""),
            "trend_topic": data.get("trend_topic", ""),
            "keyword": data.get("keyword", ""),
            "engagement_estimate": data.get("engagement_estimate", 0),
            "media_type": data.get("media_type", "text"),
            "niche_guess": data.get("niche_guess"),
            "hook_guess": data.get("hook_guess"),
            "detected_at": datetime.now(timezone.utc),
            "raw_payload": data,
            "source_name": "manual",
        }
        return self._normalize_item(raw)


class WebSourceAdapter(TrendSourceAdapter):
    platform = "web"

    async def fetch_trends(
        self, session: AsyncSession, keywords: list[str] | None = None, limit: int = 50
    ) -> list[dict]:
        config = await get_provider_config(session, "web_scraper")
        urls = config.get("target_urls", [])
        if not urls and not keywords:
            return []

        items = []
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for url in (urls if urls else []):
                try:
                    response = await client.get(
                        url,
                        headers={"User-Agent": "CreatorOps/1.0"},
                    )
                    response.raise_for_status()

                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(response.text, "html.parser")

                    title = soup.title.string if soup.title else ""
                    meta_desc = ""
                    meta_tag = soup.find("meta", {"name": "description"})
                    if meta_tag:
                        meta_desc = meta_tag.get("content", "")

                    raw = {
                        "title": (title or "")[:200],
                        "caption_text": meta_desc,
                        "source_url": url,
                        "trend_topic": "",
                        "keyword": "",
                        "engagement_estimate": 0,
                        "media_type": "article",
                        "detected_at": datetime.now(timezone.utc),
                        "raw_payload": {"url": url},
                        "source_name": "web",
                    }
                    items.append(self._normalize_item(raw))

                except Exception as e:
                    logger.error("web_scraper_error", url=url, error=str(e))

        return items[:limit]


ADAPTERS: dict[str, TrendSourceAdapter] = {
    "x": XTrendAdapter(),
    "youtube_shorts": YouTubeShortsAdapter(),
    "pinterest": PinterestTrendAdapter(),
    "google_trends": GoogleTrendsAdapter(),
    "web": WebSourceAdapter(),
    "manual": ManualSourceAdapter(),
}


def get_adapter(platform: str) -> TrendSourceAdapter | None:
    return ADAPTERS.get(platform)


def list_available_adapters() -> list[str]:
    return list(ADAPTERS.keys())
