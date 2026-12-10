"""Auto-discover and register all fetcher plugins in src/fetchers/."""

from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path

from src.fetchers.base import BaseFetcher, FetcherRegistry


def discover_fetchers() -> None:
    """Automatically import all sibling modules so @FetcherRegistry.register runs."""
    package_dir = Path(__file__).resolve().parent
    for module_info in pkgutil.iter_modules([str(package_dir)]):
        if module_info.name in {"base", "__init__"} or module_info.name.startswith("_"):
            continue
        importlib.import_module(f"{__name__}.{module_info.name}")


discover_fetchers()

__all__ = ["BaseFetcher", "FetcherRegistry", "discover_fetchers"]
