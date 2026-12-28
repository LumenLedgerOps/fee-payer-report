"""Compatibility entry point for source checkouts."""

from stellar_fee_payer_report import (
    URL,
    analyze,
    budget_report,
    fetch,
    fetch_pages,
    main,
    natural,
    records,
    unique,
)

__all__ = [
    "URL",
    "analyze",
    "budget_report",
    "fetch",
    "fetch_pages",
    "main",
    "natural",
    "records",
    "unique",
]
if __name__ == "__main__":
    raise SystemExit(main())
