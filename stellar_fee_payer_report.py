"""Reconcile charged stroops by fee account, including sponsored fees and failed transactions."""

import argparse
import json
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

URL = "https://horizon-testnet.stellar.org/transactions?order=desc&limit=100&include_failed=true"


def records(data):
    rows = data["_embedded"]["records"]
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("expected an array of Horizon records")
    return rows


def fetch_pages(count, fetch, endpoint=URL):
    combined = []
    cursors = set()
    url = endpoint
    for index in range(count):
        batch = records(fetch(url))
        if not batch:
            break
        combined.extend(batch)
        if index + 1 < count:
            cursor = batch[-1]["paging_token"]
            if not cursor or cursor in cursors:
                raise ValueError("missing or stalled Horizon cursor")
            cursors.add(cursor)
            url = endpoint + "&" + urlencode({"cursor": cursor})
    return {"_embedded": {"records": combined}}


def unique(rows):
    seen = {}
    for record in rows:
        key = record.get("hash")
        if key is not None:
            if not isinstance(key, str) or not key:
                raise ValueError("invalid hash")
            if key in seen:
                if seen[key] != record:
                    raise ValueError(f"conflicting records for {key}")
                continue
            seen[key] = record
        yield record


def natural(value):
    if (
        type(value) not in (str, int)
        or not str(value).isascii()
        or not str(value).isdigit()
    ):
        raise ValueError("expected a non-negative integer")
    return int(value)


def analyze(data, source_breakdown=False):
    rows = records(data)
    accounts = {}
    for tx in unique(rows):
        if type(tx["successful"]) is not bool:
            raise ValueError("successful must be boolean")
        payer = tx["fee_account"]
        item = accounts.setdefault(payer, {"total": 0, "sponsored": 0, "failed": 0})
        if source_breakdown:
            item.setdefault("source_accounts", {})
        fee = natural(tx["fee_charged"])
        item["total"] += fee
        if payer != tx["source_account"]:
            item["sponsored"] += fee
            if source_breakdown:
                source = item["source_accounts"].setdefault(
                    tx["source_account"],
                    {"sponsored": 0, "successful": 0, "failed": 0},
                )
                source["sponsored"] += fee
                source["successful" if tx["successful"] else "failed"] += fee
        if not tx["successful"]:
            item["failed"] += fee
    return accounts


def budget_report(accounts, limit):
    total = sum(a["total"] for a in accounts.values())
    return {
        "accounts": accounts,
        "charged": total,
        "budget": limit,
        "remaining": limit - total,
    }


def load_payer_budgets(path):
    with open(path, encoding="utf-8") as stream:
        budgets = json.load(stream)
    if not isinstance(budgets, dict):
        raise ValueError("expected a JSON object of payer budgets")
    for payer, limit in budgets.items():
        if not isinstance(payer, str) or not payer.strip():
            raise ValueError("payer identifiers must be non-empty strings")
        if type(limit) is not int or limit < 0:
            raise ValueError("payer budgets must be non-negative integers")
    return budgets


def payer_budget_report(accounts, budgets):
    result = {}
    for payer, limit in budgets.items():
        charged = accounts.get(payer, {}).get("total", 0)
        result[payer] = {
            "limit": limit,
            "charged": charged,
            "remaining": limit - charged,
        }
    return result


def concentration(accounts, count):
    if type(count) is not int or count < 1:
        raise ValueError("ranking size must be positive")
    ranked = sorted(accounts, key=lambda k: (-accounts[k]["total"], k))
    leaders = [{"payer": k, "charged": accounts[k]["total"]} for k in ranked[:count]]
    total = sum(item["total"] for item in accounts.values())
    subtotal = sum(row["charged"] for row in leaders)
    return {
        "leaders": leaders,
        "top_charged": subtotal,
        "other_charged": total - subtotal,
        "share_bps": subtotal * 10000 // total if total else None,
    }


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="%(prog)s 0.2.0")
    parser.add_argument(
        "--save-input", metavar="PATH", help="write replayable input JSON to a new file"
    )
    network = parser.add_mutually_exclusive_group()
    network.add_argument(
        "--mainnet",
        action="store_true",
        help="read public Stellar network data via Horizon",
    )
    network.add_argument(
        "--testnet",
        action="store_true",
        help="read from Stellar Testnet instead of stdin",
    )
    parser.add_argument(
        "--budget",
        type=natural,
        metavar="STROOPS",
        help="exit 2 when total fees exceed this budget",
    )
    parser.add_argument(
        "--payer-budgets",
        metavar="FILE",
        help="check per-payer stroop limits from a JSON object",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=None,
        help="fetch 1 to 20 Horizon pages of up to 100 records each",
    )
    parser.add_argument(
        "--top",
        type=natural,
        metavar="N",
        help="rank N accounts by fees and report their combined share",
    )
    parser.add_argument(
        "--source-breakdown",
        action="store_true",
        help="break sponsored fees down by source account and transaction outcome",
    )
    args = parser.parse_args()
    if args.top == 0:
        parser.error("--top must be positive")

    if args.pages is not None and (
        not (args.testnet or args.mainnet) or not 1 <= args.pages <= 20
    ):
        parser.error("--pages requires --testnet or --mainnet and a value from 1 to 20")
    try:
        payer_budgets = (
            load_payer_budgets(args.payer_budgets) if args.payer_budgets else None
        )
        endpoint = (
            URL.replace("horizon-testnet.stellar.org", "horizon.stellar.org")
            if args.mainnet
            else URL
        )
        data = (
            fetch_pages(args.pages or 1, fetch, endpoint)
            if args.testnet or args.mainnet
            else json.load(sys.stdin)
        )
        failed = False
        result = analyze(data, source_breakdown=args.source_breakdown)
        accounts = result
        if args.budget is not None:
            result = budget_report(result, args.budget)
            failed = result["remaining"] < 0
        elif args.top is not None or payer_budgets is not None:
            result = {"accounts": accounts}
        if payer_budgets is not None:
            result["payer_budgets"] = payer_budget_report(accounts, payer_budgets)
            failed = failed or any(
                item["remaining"] < 0
                for item in result["payer_budgets"].values()
            )
        if args.top is not None:
            result["concentration"] = concentration(accounts, args.top)
        output = json.dumps(result, indent=2, sort_keys=True)
        if args.save_input:
            with open(args.save_input, "x", encoding="utf-8") as stream:
                json.dump(data, stream)
                stream.write("\n")
        print(output)
        return 2 if failed else 0
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        print(f"Cannot process Horizon data: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
