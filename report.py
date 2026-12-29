"""Compatibility entry point for source checkouts."""

from stellar_fee_payer_report import (
    URL,
    analyze,
    budget_report,
    fetch,
    fetch_pages,
    load_payer_budgets,
    main,
    natural,
    payer_budget_report,
    records,
    unique,
)

__all__ = [
    "URL",
    "analyze",
    "budget_report",
    "fetch",
    "fetch_pages",
    "load_payer_budgets",
    "main",
    "natural",
    "payer_budget_report",
    "records",
    "unique",
]
if __name__ == "__main__":
    raise SystemExit(main())
