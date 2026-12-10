"""BaseFetcher interface, Plugin Registry, and HTTP retry helper."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, TypeVar

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from src.config import BaseFetcherConfig
from src.models import RawItem

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=type["BaseFetcher"])


class BaseFetcher(ABC):
    """Abstract base class for all data source fetcher plugins."""

    name: str = ""

    def __init__(self, config: BaseFetcherConfig) -> None:
        self.config = config
        self.timeout_seconds = config.timeout_seconds
        self.retries = config.retries

    @abstractmethod
    def fetch(self) -> list[RawItem]:
        """Fetch raw AI items from the upstream source."""

    def get_extra(self, key: str, default: Any = None) -> Any:
        """Read plugin-specific config fields safely from config.yaml."""
        extra = getattr(self.config, "model_extra", None) or {}
        return extra.get(key, default)

    def http_get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Perform an HTTP GET with configured timeout and exponential retry."""
        merged_headers = {
            "User-Agent": "AI-Daily-Radar/1.0 (+https://github.com)",
            **(headers or {}),
        }

        @retry(
            stop=stop_after_attempt(self.retries),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
            reraise=True,
        )
        def _do_request() -> httpx.Response:
            with httpx.Client(
                timeout=self.timeout_seconds,
                follow_redirects=True,
                headers=merged_headers,
            ) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                return response

        return _do_request()


class FetcherRegistry:
    """Plugin registry mapping fetcher names in config.yaml to Fetcher classes."""

    _registry: dict[str, type[BaseFetcher]] = {}

    @classmethod
    def register(cls, name: str) -> Callable[[F], F]:
        """Class decorator to register a fetcher plugin under a unique name."""

        def decorator(fetcher_cls: F) -> F:
            fetcher_cls.name = name
            cls._registry[name] = fetcher_cls
            return fetcher_cls

        return decorator

    @classmethod
    def get(cls, name: str) -> type[BaseFetcher] | None:
        return cls._registry.get(name)

    @classmethod
    def list_registered(cls) -> list[str]:
        return sorted(cls._registry.keys())

    @classmethod
    def build_enabled(
        cls,
        fetcher_configs: dict[str, BaseFetcherConfig],
    ) -> list[tuple[str, BaseFetcher | None, bool, str | None]]:
        """Instantiate all fetchers listed in config.yaml.

        Returns list of tuples: (name, instance_or_none, enabled, error_if_unregistered).
        """
        result: list[tuple[str, BaseFetcher | None, bool, str | None]] = []
        for name, cfg in fetcher_configs.items():
            if not cfg.enabled:
                result.append((name, None, False, None))
                continue
            fetcher_cls = cls.get(name)
            if fetcher_cls is None:
                msg = f"Fetcher plugin '{name}' is enabled in config.yaml but not registered."
                logger.warning(msg)
                result.append((name, None, True, msg))
                continue
            result.append((name, fetcher_cls(cfg), True, None))
        return result
