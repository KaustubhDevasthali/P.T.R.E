# PTRE — Payment Transaction Reconciliation Engine

Offline, deterministic reconciliation of fictional merchant and processor records. Target Python 3.12+, standard library and SQLite only. No external services.

## Quick start

From the repository root:

```sh
python -m unittest discover -s tests -v
python -m ptre --db demo.sqlite3 ingest samples/merchant.csv
python -m ptre --db demo.sqlite3 ingest samples/processor.csv
python -m ptre --db demo.sqlite3 reconcile
```

Expected: four records inserted per file on a fresh database; one exact match (R1), one amount mismatch (R2), one missing counterpart (R3), one ambiguous group (R4). Re-importing identical files inserts zero records. Conflicting IDs reject the entire import. Amounts are integer minor units, not floating-point values. Totals are separated by currency.

## Baseline semantics

CSV columns: source (merchant or processor), record_id (unique within source), provider, reference, currency, amount_minor (positive integer), booked_on (ISO date). Matching requires a unique record on each side with the same provider, reference, currency and amount. Missing references and ambiguous groups are not guessed. Booking dates are stored but not used as matching constraints yet. Reconciliation is read-only and recalculated on demand. All sample records are fictional.

## Next steps

1. Provider-specific normalization, record types and settlement model.
2. Candidate generation without common identifiers; exact small-case reference solver.
3. One-to-many and many-to-many constrained matching, fees, refunds and partial settlements.
4. Durable reconciliation evidence, incremental invalidation and independent verification.
5. Synthetic scale testing toward one million records.

## Limitations

Starter only: no real payment integration, settlement accounting, date-window matching, cross-currency conversion, persisted match decisions, advanced matching, incremental reconciliation or scale guarantees. Current grouping uses memory proportional to input size. Tests validate the baseline, not global matching optimality.
