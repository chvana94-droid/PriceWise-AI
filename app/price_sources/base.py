"""Abstract interface for pluggable e-commerce price data sources.

PriceWise AI never scrapes live marketplaces; instead, authorized data
connectors or CSV imports implement this clean PriceSource contract.
"""

from abc import ABC, abstractmethod


class PriceSource(ABC):
    """Contract that every price data provider must implement."""

    source_name: str = "base"

    @abstractmethod
    def fetch_records(self) -> list[dict]:
        """Return normalized daily price rows ready for PriceHistory insertion."""
        raise NotImplementedError
