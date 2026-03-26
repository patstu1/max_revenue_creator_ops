from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class NormalizedTrendItem:
    title: str
    description: str | None = None
    url: str | None = None
    external_id: str | None = None
    trending_score: float = 0.0
    freshness_score: float = 1.0
    tags: list[str] = field(default_factory=list)
    extra_data: dict = field(default_factory=dict)


class BaseTrendAdapter(ABC):
    @property
    @abstractmethod
    def adapter_type(self) -> str:
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        pass

    @abstractmethod
    async def fetch(self, config: dict) -> list[NormalizedTrendItem]:
        pass

    def validate_config(self, config: dict) -> list[str]:
        return []
