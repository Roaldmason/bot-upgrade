from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Quote


class OddsProvider(ABC):
    name = "provider"

    @abstractmethod
    def fetch_quotes(self) -> list[Quote]:
        """Return decimal-odds quotes. Must raise on hard failure so the scanner can log and continue."""
