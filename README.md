# fee-payer-report

Reconcile charged stroops by fee account, including sponsored fees and failed transactions. Counts are limited to supplied transactions.

## Run

Use Python 3.11 or newer. No installation or keys are needed.

```sh
python3 report.py < example.json
python3 report.py --testnet
python3 -m unittest
```

The live command reads a single response from [transactions](https://horizon-testnet.stellar.org/transactions?order=desc&limit=100).
For offline analysis pipe a Horizon JSON response into standard input.
Use a single network and avoid overlapping records. No pagination or deduplication is performed.

## Example output

```json
{
  "A": {
    "total": 200,
    "sponsored": 100,
    "failed": 100
  }
}
```

## Contributing

Include a minimal synthetic Horizon fixture and a regression test with each behavior change.
Keep tests offline and avoid including private customer data.

Licensed under Apache-2.0.
