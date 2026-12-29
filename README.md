# fee-payer-report

Reconcile charged stroops by fee account, including sponsored fees and failed transactions. Counts are limited to supplied transactions.

## Find concentrated spending

[Try the interactive demo](https://lumenledgerops.github.io/.github/#demo/fee-payer-report) · [Open issues](https://github.com/LumenLedgerOps/fee-payer-report/issues)

The top five payers cover 95% of fees. Set Top payers to 1 to see ALPHA’s 40% share.

Choose **Download JSON** in the demo. From this repository, run the following with the downloaded file in your current directory. This example uses synthetic records and requires only Python 3.11 or newer.

```sh
python3 report.py --top 5 < fee-payer-report-demo.snapshot.json
```

## Install the preview

From a source checkout on Python 3.11 or newer, run these commands in a virtual environment. The installed command has no runtime dependencies beyond Python.

```sh
python -m pip install .
stellar-fee-payer-report --version
stellar-fee-payer-report --testnet --save-input testnet.snapshot.json > first.json
stellar-fee-payer-report < testnet.snapshot.json > replay.json
diff -u first.json replay.json
```

The last command should produce no differences. Use a fresh filename for each capture. The CLI refuses to replace an existing snapshot. A snapshot contains the input to the analysis, including any identifiers in the response. Keep it private when processing customer data.

Use `--mainnet` for read-only access to the public Stellar network. Without a network option the command reads stdin. Snapshots do not record the network, so keep the network name in your filename.

## Measure payer concentration

```sh
stellar-fee-payer-report --top 5 --budget 250 < example.json
```

The sample contains one payer covering 200 stroops. Its share is 10,000 basis points (100%). Ranking uses total charged fees, with ties ordered by account ID. A zero total produces a null share. Shares round down to whole basis points. The budget still covers all payers. The concentration summary includes the combined charge for the selected payers and the remainder, so the two amounts reconcile to the full sample.

## Python integration

```python
import json
from pathlib import Path
from stellar_fee_payer_report import analyze

snapshot = json.loads(Path("testnet.snapshot.json").read_text())
print(analyze(snapshot))
```

## Try it offline

Use Python 3.11 or newer with the standard library. Run from the repository root. The sample identifiers are synthetic.

```sh
python3 report.py < example.json
```

```json
{
  "A": {
    "failed": 100,
    "sponsored": 100,
    "total": 200
  }
}
```

## Include failed transactions and enforce a fee budget

```sh
python3 report.py --budget 250 < example.json
```

Account A pays 200 stroops against a budget of 250. The failed transaction is also sponsored, so both subtotals include the same 100 stroops. Remaining budget is 50.

```json
{
  "accounts": {
    "A": {
      "failed": 100,
      "sponsored": 100,
      "total": 200
    }
  },
  "budget": 250,
  "charged": 200,
  "remaining": 50
}
```

The live query includes failed transactions. Sponsored means the fee account differs from the source account. Total includes each transaction once. One XLM equals 10,000,000 stroops. A budget applies to the supplied window across all payers. Exceeding it returns status 2 with the report. Equality passes.

## Break down sponsored fees by source account

Use `--source-breakdown` to add a `source_accounts` mapping under each payer. Each source account reports sponsored fees split by successful and failed transactions; self-paid fees remain in the payer's totals but are excluded from this mapping. Duplicate transaction hashes are counted once.

```sh
python3 report.py --source-breakdown < source-breakdown.json
```

In this synthetic example, payer P sponsored 22 stroops for clients C1 and C2. C1 also paid 11 stroops itself; that fee appears under C1's payer totals, not P's sponsored breakdown.

```json
{
  "C1": {
    "failed": 0,
    "source_accounts": {},
    "sponsored": 0,
    "total": 11
  },
  "P": {
    "failed": 5,
    "source_accounts": {
      "C1": {
        "failed": 3,
        "sponsored": 13,
        "successful": 10
      },
      "C2": {
        "failed": 2,
        "sponsored": 9,
        "successful": 7
      }
    },
    "sponsored": 22,
    "total": 22
  }
}
```

For each source account, `sponsored` equals `successful + failed`; the source-account subtotals reconcile to the payer's `sponsored` amount. Without the option, report fields and output remain unchanged.

## Check individual payer budgets

Pass a local JSON object mapping fee account IDs to non-negative integer stroop limits. Configured payers without transactions are included with zero charged. Other payers remain in the ordinary account totals. A breach of either an individual limit or `--budget` returns status 2 with the JSON report; equality passes.

```sh
python3 report.py --payer-budgets payer-budgets.json < example.json
```

In this synthetic example, payer A is charged 200 stroops against a limit of 199, while configured payer B has no charges and retains all 50 stroops.

```json
{
  "accounts": {
    "A": {
      "failed": 100,
      "sponsored": 100,
      "total": 200
    }
  },
  "payer_budgets": {
    "A": {
      "charged": 200,
      "limit": 199,
      "remaining": -1
    },
    "B": {
      "charged": 0,
      "limit": 50,
      "remaining": 50
    }
  }
}
```

`--payer-budgets` can be combined with `--budget` and `--top`. All reports use the same deduplicated payer totals; no budget state is persisted.

## Read Stellar Testnet

```sh
python3 report.py --testnet --pages 2
```

[Inspect the raw Horizon response](https://horizon-testnet.stellar.org/transactions?order=desc&limit=100&include_failed=true). The offline command expects the same JSON structure. Save the raw response to replay an observation later. Report output has a different structure.

Live reads default to one page. Use `--pages N` with either network for 1 to 20 pages, each containing up to 100 rows. The last paging token selects the next page. An empty page stops the scan. Pages can change during collection. Identical records sharing a `hash` count once. Conflicting copies cause an error. Rows without this field count individually.

The CLI writes JSON to stdout. Input and network errors return status 1 with a diagnostic on stderr. Invalid command options return status 2. The tool reads public data and never needs a wallet or signing key.

## Development

Run `python3 -m unittest -v` for the offline suite. See [contributing](CONTRIBUTING.md) for a project idea and how to report an unexpected result.

Licensed under [Apache-2.0](LICENSE).
