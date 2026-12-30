# Riyue Evidence Core — v0.1.0

A small, offline Python library and CLI for reproducible evidence reconciliation. This is a scoped extraction of the Riyue 8922/8923 project, not the full private 14-role agent platform. It checks submitted revenue statements and explicitly synthetic ledgers with integer-cent arithmetic and a separate SQLite recomputation.

## Quick start

Python 3.10+; standard library only. From this directory:

    python3 -m riyue_evidence revenue examples/revenue.csv --start 2026-01-01 --end 2026-03-31
    python3 -m riyue_evidence simulate examples/synthetic-ledger.json
    python3 -m unittest discover -s tests -v

Revenue demo: 200,000 cents, including an explicit zero. Synthetic review demo: revenue 195,000 cents, gross profit 95,000, scenario profit 60,000, and net receipts 175,000. Input references and fingerprints are returned for reproducibility. Missing fields remain missing; a partial synthetic submission cannot claim a complete result. Exit codes: 0 validated, 2 partial, 1 rejected.

This tool does not verify the authenticity of original invoices, constitute an audit, connect to live accounting systems, or make business decisions. A matching fingerprint demonstrates content equality, not the truth of the underlying data. No model, API key, internet connection, or customer data is included or required. The examples are synthetic.

Licensed under MIT (see LICENSE). Reproducible bug reports, synthetic fixtures, and pull requests are welcome. Please do not post customer data, credentials, or original vouchers in issues. No claim is made about external adoption, actual customer savings, or suitability for regulated accounting. See the Chinese README and release review.
