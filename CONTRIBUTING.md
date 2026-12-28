# Contributing to fee-payer-report

## Break down sponsored fees by source account

A payer operating a fee service needs to attribute spending across clients. Add an optional breakdown nested under each payer.

Use fee_account and source_account. Report successful and failed sponsored costs separately. Test two clients, a self-paid transaction and a repeated transaction hash. Subtotals must reconcile to sponsored.

Check [open issues](https://github.com/LumenLedgerOps/fee-payer-report/issues) for current work. Other use cases are welcome.

## Reproduce a problem

Run `python3 report.py --budget 250 < example.json` as a reference. Include your Python version, exact command, expected output and a minimal synthetic response. Keep secrets, customer identifiers and transaction histories out of public reports.

## Submit a change

1. Start from main and create a topic branch.
2. Add a failing example to test_workflows.py. Keep network access out of the test suite.
3. Update `stellar_fee_payer_report.py` and preserve the default JSON format unless a migration is documented.
4. Run `python3 -m unittest -v` and replay both README examples.
5. Explain the user impact in the pull request and include before and after output.

Live Testnet checks are optional. Record the network, observation time and sample size when describing a live result.
