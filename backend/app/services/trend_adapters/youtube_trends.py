import hashlib
import structlog
import httpx
from bs4 import BeautifulSoup

from app.services.trend_adapters.base import BaseTrendAdapter, NormalizedTrendItem

logger = structlog.get_logger()

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_TRENDING_URL = "https://www.youtube.com/feed/trending"


class YouTubeTrendsAdapter(BaseTrendAdapter):
    @property
    def adapter_type(self) -> str:
        return "youtube_trends"

    @property
    def display_name(self) -> str:
        return "YouTube Trending"

    async def fetch(self, config: dict) -> list[NormalizedTrendItem]:
        api_key = config.get("api_key")

        if api_key:
            return await self._fetch_via_api(api_key, config)

        return await self._fetch_via_scrape(config)

    async def _fetch_via_api(
        self, api_key: str, config: dict
    ) -> list[NormalizedTrendItem]:
        region = config.get("region", "US")
        max_results = min(config.get("max_results", 50), 50)
        category_id = config.get("category_id", "")

        params = {
            "part": "snippet,statistics",
            "chart": "mostPopular",
            "regionCode": region,
            "maxResults": max_results,
            "key": api_key,
        }
        if category_id:
            params["videoCategoryId"] = category_id

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(f"{YOUTUBE_API_BASE}/videos", params=params)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as e:
            logger.error("youtube_api_fetch_failed", error=str(e))
            return []

        items: list[NormalizedTrendItem] = []
        for rank, video in enumerate(data.get("items", []), 1):
            snippet = video.get("snippet", {})
            stats = video.get("statistics", {})
            video_id = video.get("id", "")

            view_count = int(stats.get("viewCount", 0))
            like_count = int(stats.get("likeCount", 0))
            comment_count = int(stats.get("commentCount", 0))

            score = min(100, (view_count / 100_000) + (like_count / 10_000))
            score = round(max(score, 100 - (rank * 2)), 2)

            items.append(
                NormalizedTrendItem(
                    title=snippet.get("title", "")[:500],
                    description=snippet.get("description", "")[:500],
                    url=f"https://www.youtube.com/watch?v={video_id}",
                    external_id=video_id,
                    trending_score=score,
                    tags=["youtube", region.lower(), snippet.get("categoryId", "")],
                    extra_data={
                        "channel": snippet.get("channelTitle", ""),
                        "channel_id": snippet.get("channelId", ""),
                        "view_count": view_count,
                        "like_count": like_count,
                        "comment_count": comment_count,
                        "published_at": snippet.get("publishedAt", ""),
                        "rank": rank,
                        "region": region,
                    },
                )
            )

        return items

    async def _fetch_via_scrape(
        self, config: dict
    ) -> list[NormalizedTrendItem]:
        region = config.get("region", "US")
        url = config.get("url", YOUTUBE_TRENDING_URL)

        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }

        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
                response = await client.get(url, headers=headers, params={"gl": region})
                response.raise_for_status()
        except httpx.HTTPError as e:
            logger.error("youtube_scrape_failed", url=url, error=str(e))
            return []

        return self._parse_html(response.text, region)

    def _parse_html(self, html: str, region: str) -> list[NormalizedTrendItem]:
        import json
        import re

        items: list[NormalizedTrendItem] = []

        yt_data_match = re.search(r"var ytInitialData = ({.*?});", html)
        if yt_data_match:
            try:
                yt_data = json.loads(yt_data_match.group(1))
                items = self._extract_from_yt_data(yt_data, region)
                if items:
                    return items
            except (json.JSONDecodeError, KeyError):
                pass

        soup = BeautifulSoup(html, "lxml")
        seen: set[str] = set()
        for rank, el in enumerate(soup.find_all(["h3", "a"], limit=100), 1):
            title = el.get_text(strip=True)
            if not title or len(title) < 10:
                continue
            norm = title.lower().strip()
            if norm in seen:
                continue
            seen.add(norm)
            href = el.get("href", "")
            vid_url = None
            if "/watch" in href:
                vid_url = f"https://www.youtube.com{href}" if href.startswith("/") else href

            score = max(0, 100 - (rank * 2))
            items.append(
                NormalizedTrendItem(
                    title=title[:500],
                    url=vid_url,
                    external_id=hashlib.md5(norm.encode()).hexdigest()[:16],
                    trending_score=score,
                    tags=["youtube", region.lower()],
                    extra_data={"rank": rank, "region": region, "method": "scrape"},
                )
            )
            if len(items) >= 50:
                break

        return items

    def _extract_from_yt_data(
        self, data: dict, region: str
    ) -> list[NormalizedTrendItem]:
        items: list[NormalizedTrendItem] = []

        def find_videos(obj, depth=0):
            if depth > 10 or len(items) >= 50:
                return
            if isinstance(obj, dict):
                if "videoId" in obj and "title" in obj.get("headline", obj):
                    title_obj = obj.get("headline", {}) or obj.get("title", {})
                    title = ""
                    if isinstance(title_obj, dict):
                        runs = title_obj.get("runs", [])
                        title = "".join(r.get("text", "") for r in runs) if runs else title_obj.get("simpleText", "")
                    elif isinstance(title_obj, str):
                        title = title_obj
                    if title:
                        vid_id = obj["videoId"]
                        rank = len(items) + 1
                        items.append(
                            NormalizedTrendItem(
                                title=title[:500],
                                url=f"https://www.youtube.com/watch?v={vid_id}",
                                external_id=vid_id,
                                trending_score=max(0, 100 - (rank * 2)),
                                tags=["youtube", region.lower()],
                                extra_data={"rank": rank, "region": region, "method": "yt_data"},
                            )
                        )
                for v in obj.values():
                    find_videos(v, depth + 1)
            elif isinstance(obj, list):
                for item in obj:
                    find_videos(item, depth + 1)

        find_videos(data)
        return items
