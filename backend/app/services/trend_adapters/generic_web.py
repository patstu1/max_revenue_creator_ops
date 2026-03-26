import hashlib
import structlog
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from app.services.trend_adapters.base import BaseTrendAdapter, NormalizedTrendItem

logger = structlog.get_logger()

HEADLINE_TAGS = ["h1", "h2", "h3"]
MIN_TITLE_LENGTH = 15
MAX_ITEMS = 50


class GenericWebAdapter(BaseTrendAdapter):
    @property
    def adapter_type(self) -> str:
        return "generic_web"

    @property
    def display_name(self) -> str:
        return "Generic Web Scraper"

    def validate_config(self, config: dict) -> list[str]:
        if not config.get("url"):
            return ["'url' is required in source config"]
        return []

    async def fetch(self, config: dict) -> list[NormalizedTrendItem]:
        url = config.get("url")
        if not url:
            return []

        selector = config.get("selector")
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
                response = await client.get(url, headers=headers)
                response.raise_for_status()
        except httpx.HTTPError as e:
            logger.error("generic_web_fetch_failed", url=url, error=str(e))
            return []

        content_type = response.headers.get("content-type", "")

        if "xml" in content_type or "rss" in content_type:
            return self._parse_rss(response.text, url)

        return self._parse_html(response.text, url, selector)

    def _parse_html(
        self, html: str, base_url: str, selector: str | None
    ) -> list[NormalizedTrendItem]:
        soup = BeautifulSoup(html, "lxml")
        items: list[NormalizedTrendItem] = []
        seen_titles: set[str] = set()

        elements = []
        if selector:
            elements = soup.select(selector)
        else:
            for tag_name in HEADLINE_TAGS:
                elements.extend(soup.find_all(tag_name))
            if len(elements) < 5:
                for a_tag in soup.find_all("a"):
                    text = a_tag.get_text(strip=True)
                    if len(text) >= MIN_TITLE_LENGTH:
                        elements.append(a_tag)

        rank = 0
        for el in elements:
            title = el.get_text(strip=True)
            if not title or len(title) < MIN_TITLE_LENGTH:
                continue

            normalized = title.lower().strip()
            if normalized in seen_titles:
                continue
            seen_titles.add(normalized)

            href = el.get("href", "")
            if el.name != "a":
                link = el.find("a")
                if link:
                    href = link.get("href", "")

            item_url = None
            if href:
                item_url = urljoin(base_url, href) if not href.startswith("http") else href

            rank += 1
            score = max(0, 100 - (rank * 2))

            items.append(
                NormalizedTrendItem(
                    title=title[:500],
                    url=item_url,
                    external_id=hashlib.md5(normalized.encode()).hexdigest()[:16],
                    trending_score=score,
                    tags=["web"],
                    extra_data={"source_url": base_url, "rank": rank},
                )
            )

            if len(items) >= MAX_ITEMS:
                break

        return items

    def _parse_rss(self, xml_text: str, base_url: str) -> list[NormalizedTrendItem]:
        soup = BeautifulSoup(xml_text, "lxml-xml")
        items: list[NormalizedTrendItem] = []

        entries = soup.find_all("item") or soup.find_all("entry")
        for rank, entry in enumerate(entries[:MAX_ITEMS], 1):
            title_el = entry.find("title")
            link_el = entry.find("link")
            desc_el = entry.find("description") or entry.find("summary")
            guid_el = entry.find("guid") or entry.find("id")

            title = title_el.get_text(strip=True) if title_el else None
            if not title:
                continue

            link = ""
            if link_el:
                link = link_el.get("href", "") or link_el.get_text(strip=True)

            description = desc_el.get_text(strip=True)[:500] if desc_el else None
            external_id = guid_el.get_text(strip=True) if guid_el else None

            score = max(0, 100 - (rank * 2))

            items.append(
                NormalizedTrendItem(
                    title=title[:500],
                    description=description,
                    url=link if link.startswith("http") else None,
                    external_id=external_id,
                    trending_score=score,
                    tags=["rss"],
                    extra_data={"source_url": base_url, "rank": rank},
                )
            )

        return items
