"""CLI entry point for AI Daily Radar Agent."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.config import load_config
from src.pipeline import run_notify_only, run_pipeline


def configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AI Daily Radar — Automated AI news fetcher, summarizer, and PWA push agent."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.yaml"),
        help="Path to YAML configuration file (default: config.yaml).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch real API data and write docs/data/*.json without updating seen_items.json or sending Web Push.",
    )
    parser.add_argument(
        "--skip-notify",
        action="store_true",
        help="Run full pipeline and update storage/docs/data, but do not send Web Push yet.",
    )
    parser.add_argument(
        "--notify-only",
        action="store_true",
        help="Send Web Push for the latest saved digest (used after Git Push + Pages deploy).",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = parse_args(argv)
    configure_logging(verbose=args.verbose)
    logger = logging.getLogger("main")

    try:
        config = load_config(args.config)
    except Exception as exc:
        logger.error("Configuration validation failed: %s", exc)
        return 1

    if args.notify_only:
        sent = run_notify_only(config)
        logger.info("Notify-only finished. Devices notified: %d", sent)
        return 0

    digest, status = run_pipeline(
        config,
        dry_run=args.dry_run,
        skip_notify=args.skip_notify,
    )
    logger.info(
        "Run completed | status=%s | summarizer=%s | items=%d | date=%s",
        status.overall_status,
        status.summarizer_used,
        len(digest.items) if digest else 0,
        status.digest_date,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
