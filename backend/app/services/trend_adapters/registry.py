from app.services.trend_adapters.base import BaseTrendAdapter
from app.services.trend_adapters.generic_web import GenericWebAdapter
from app.services.trend_adapters.x_trends import XTrendsAdapter
from app.services.trend_adapters.pinterest_trends import PinterestTrendsAdapter
from app.services.trend_adapters.youtube_trends import YouTubeTrendsAdapter

ADAPTER_MAP: dict[str, type[BaseTrendAdapter]] = {
    "generic_web": GenericWebAdapter,
    "x_trends": XTrendsAdapter,
    "pinterest_trends": PinterestTrendsAdapter,
    "youtube_trends": YouTubeTrendsAdapter,
}

ADAPTER_INFO = [
    {"type": key, "name": cls().display_name}
    for key, cls in ADAPTER_MAP.items()
]


def get_adapter(adapter_type: str) -> BaseTrendAdapter:
    cls = ADAPTER_MAP.get(adapter_type)
    if cls is None:
        raise ValueError(f"Unknown adapter type: {adapter_type}. Available: {list(ADAPTER_MAP.keys())}")
    return cls()
