from .base import OddsProvider
from .demo import DemoOddsProvider
from .aggregator import AggregatorOddsProvider
from .odds_api import TheOddsApiProvider
from ..bookmakers import DEFAULT_BOOKMAKERS
from ..config import Settings


def build_providers(settings: Settings) -> list[OddsProvider]:
    source = settings.odds_source
    if source == "demo":
        return [DemoOddsProvider(settings.enabled_bookmakers)]
    if source == "aggregator":
        if not settings.aggregator_url:
            raise RuntimeError("AGGREGATOR_URL is required when ODDS_SOURCE=aggregator")
        return [AggregatorOddsProvider(settings.aggregator_url, settings.aggregator_key, settings.request_timeout)]
    if source == "odds_api":
        if not settings.odds_api_key:
            raise RuntimeError("ODDS_API_KEY is required when ODDS_SOURCE=odds_api")
        sports = [s.strip() for s in settings.odds_api_sports.split(",") if s.strip()]
        return [TheOddsApiProvider(settings.odds_api_key, settings.odds_api_regions, sports, settings.request_timeout)]
    raise RuntimeError(f"Unknown ODDS_SOURCE: {settings.odds_source!r}. Use demo, aggregator or odds_api.")


__all__ = ["OddsProvider", "DemoOddsProvider", "AggregatorOddsProvider", "TheOddsApiProvider", "build_providers", "DEFAULT_BOOKMAKERS"]
