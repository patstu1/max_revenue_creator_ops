import structlog
import httpx

from app.services.trend_adapters.base import BaseTrendAdapter, NormalizedTrendItem

logger = structlog.get_logger()

X_API_BASE = "https://api.x.com"
TRENDS_ENDPOINT = "/2/trends/by/woeid/{woeid}"
SEARCH_ENDPOINT = "/2/tweets/search/recent"


class XTrendsAdapter(BaseTrendAdapter):
    @property
    def adapter_type(self) -> str:
        return "x_trends"

    @property
    def display_name(self) -> str:
        return "X / Twitter Trends"

    def validate_config(self, config: dict) -> list[str]:
        errors = []
        if not config.get("bearer_token"):
            errors.append("'bearer_token' is required for X API access")
        return errors

    async def fetch(self, config: dict) -> list[NormalizedTrendItem]:
        bearer_token = config.get("bearer_token")
        if not bearer_token:
            logger.warning("x_trends_no_token", detail="Bearer token not configured")
            return []

        woeid = config.get("woeid", "1")
        method = config.get("method", "trends")

        if method == "search":
            return await self._fetch_search(bearer_token, config)

        return await self._fetch_trends(bearer_token, woeid)

    async def _fetch_trends(
        self, bearer_token: str, woeid: str
    ) -> list[NormalizedTrendItem]:
        headers = {
            "Authorization": f"Bearer {bearer_token}",
            "User-Agent": "CreatorOps/1.0",
        }

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    f"{X_API_BASE}/1.1/trends/place.json",
                    params={"id": woeid},
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as e:
            logger.error("x_trends_fetch_failed", error=str(e))
            return []

        items: list[NormalizedTrendItem] = []
        if not data or not isinstance(data, list) or len(data) == 0:
            return items

        trends = data[0].get("trends", [])
        for rank, trend in enumerate(trends, 1):
            name = trend.get("name", "")
            tweet_volume = trend.get("tweet_volume") or 0
            query = trend.get("query", "")

            score = min(100, tweet_volume / 1000) if tweet_volume else max(0, 100 - (rank * 2))

            items.append(
                NormalizedTrendItem(
                    title=name,
                    url=trend.get("url"),
                    external_id=query or name,
                    trending_score=round(score, 2),
                    tags=["twitter", "x"],
                    extra_data={
                        "tweet_volume": tweet_volume,
                        "rank": rank,
                        "query": query,
                        "woeid": woeid,
                    },
                )
            )

        return items

    async def _fetch_search(
        self, bearer_token: str, config: dict
    ) -> list[NormalizedTrendItem]:
        query = config.get("search_query", "")
        if not query:
            return []

        headers = {
            "Authorization": f"Bearer {bearer_token}",
            "User-Agent": "CreatorOps/1.0",
        }
        params = {
            "query": query,
            "max_results": config.get("max_results", 20),
            "tweet.fields": "public_metrics,created_at",
        }

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    f"{X_API_BASE}{SEARCH_ENDPOINT}",
                    params=params,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as e:
            logger.error("x_search_fetch_failed", error=str(e))
            return []

        items: list[NormalizedTrendItem] = []
        for rank, tweet in enumerate(data.get("data", []), 1):
            metrics = tweet.get("public_metrics", {})
            engagement = (
                metrics.get("like_count", 0)
                + metrics.get("retweet_count", 0) * 2
                + metrics.get("reply_count", 0)
            )
            score = min(100, engagement / 100)

            items.append(
                NormalizedTrendItem(
                    title=tweet.get("text", "")[:500],
                    external_id=tweet.get("id"),
                    trending_score=round(score, 2),
                    tags=["twitter", "x", "search"],
                    extra_data={
                        "metrics": metrics,
                        "rank": rank,
                        "query": query,
                    },
                )
            )

        return items
