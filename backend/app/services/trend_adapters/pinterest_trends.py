import hashlib
import structlog
import httpx
from bs4 import BeautifulSoup

from app.services.trend_adapters.base import BaseTrendAdapter, NormalizedTrendItem

logger = structlog.get_logger()

PINTEREST_TRENDS_URL = "https://trends.pinterest.com"
PINTEREST_EXPLORE_URL = "https://www.pinterest.com/ideas/"


class PinterestTrendsAdapter(BaseTrendAdapter):
    @property
    def adapter_type(self) -> str:
        return "pinterest_trends"

    @property
    def display_name(self) -> str:
        return "Pinterest Trends"

    async def fetch(self, config: dict) -> list[NormalizedTrendItem]:
        category = config.get("category", "")
        region = config.get("region", "us")
        url = config.get("url", PINTEREST_TRENDS_URL)

        if category:
            url = f"{PINTEREST_EXPLORE_URL}{category}/"

        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
                response = await client.get(url, headers=headers)
                response.raise_for_status()
        except httpx.HTTPError as e:
            logger.error("pinterest_fetch_failed", url=url, error=str(e))
            return []

        return self._parse_response(response.text, url, region)

    def _parse_response(
        self, html: str, source_url: str, region: str
    ) -> list[NormalizedTrendItem]:
        soup = BeautifulSoup(html, "lxml")
        items: list[NormalizedTrendItem] = []
        seen: set[str] = set()

        trend_elements = (
            soup.select("[data-test-id='trendCard']")
            or soup.select("[data-test-id='pinWrapper']")
            or soup.select(".trendCard")
            or []
        )

        if trend_elements:
            for rank, el in enumerate(trend_elements[:50], 1):
                title_el = el.find(["h2", "h3", "span", "div"], class_=lambda c: c and "title" in str(c).lower()) or el.find(["h2", "h3"])
                title = title_el.get_text(strip=True) if title_el else el.get_text(strip=True)[:200]
                if not title or len(title) < 3:
                    continue
                norm = title.lower().strip()
                if norm in seen:
                    continue
                seen.add(norm)
                link = el.find("a")
                href = link.get("href", "") if link else ""
                item_url = f"https://www.pinterest.com{href}" if href.startswith("/") else (href if href.startswith("http") else None)
                score = max(0, 100 - (rank * 2))
                items.append(
                    NormalizedTrendItem(
                        title=title[:500],
                        url=item_url,
                        external_id=hashlib.md5(norm.encode()).hexdigest()[:16],
                        trending_score=score,
                        tags=["pinterest", region],
                        extra_data={"rank": rank, "source_url": source_url, "region": region},
                    )
                )
            return items

        for tag in ["h2", "h3", "h4"]:
            for rank, el in enumerate(soup.find_all(tag)[:30], len(items) + 1):
                title = el.get_text(strip=True)
                if not title or len(title) < 5:
                    continue
                norm = title.lower().strip()
                if norm in seen:
                    continue
                seen.add(norm)
                link = el.find("a") or el.find_parent("a")
                href = link.get("href", "") if link else ""
                item_url = f"https://www.pinterest.com{href}" if href.startswith("/") else (href if href.startswith("http") else None)
                score = max(0, 100 - (rank * 2))
                items.append(
                    NormalizedTrendItem(
                        title=title[:500],
                        url=item_url,
                        external_id=hashlib.md5(norm.encode()).hexdigest()[:16],
                        trending_score=score,
                        tags=["pinterest", region],
                        extra_data={"rank": rank, "source_url": source_url},
                    )
                )
                if len(items) >= 50:
                    break
            if len(items) >= 50:
                break

        return items
