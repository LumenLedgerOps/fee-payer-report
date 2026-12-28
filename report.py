import argparse
import json
import sys
from urllib.request import urlopen

URL = 'https://horizon-testnet.stellar.org/transactions?order=desc&limit=100'


def analyze(data):
    rows = data["_embedded"]["records"]
    accounts = {}
    for tx in rows:
        payer = tx['fee_account']
        item = accounts.setdefault(payer, dict(total=0, sponsored=0, failed=0))
        fee = int(tx['fee_charged'])
        item['total'] += fee
        if payer != tx['source_account']:
            item['sponsored'] += fee
        if not tx['successful']:
            item['failed'] += fee
    return accounts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--testnet", action="store_true")
    args = parser.parse_args()
    try:
        if args.testnet:
            with urlopen(URL, timeout=20) as response:
                data = json.load(response)
        else:
            data = json.load(sys.stdin)
        print(json.dumps(analyze(data), indent=2, sort_keys=True))
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        sys.exit(f"Cannot process Horizon data: {error}")
