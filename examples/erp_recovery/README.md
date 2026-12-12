# 100 invoices, 100 confirmations, 120 postings

**¿Cómo detectarías el duplicado si todas las facturas aparecen como confirmadas?** En este experimento con datos sintéticos, la respuesta se comprueba en el libro del ERP simulado. Comparamos cuatro estrategias para recuperar envíos cuando se pierde la confirmación.

[Implementation](recovery.py) · [Run the experiment](experiment.py) · [Measured results](results.json) · [15 tests](test_recovery.py) · [CI runs](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/workflows/erp-recovery.yml)

## Where this fits

The [invoice lab](../invoice_lab) covers an ERP failure **before** the write. This companion experiment starts with approved, structured invoice data and tests a second failure point. The receiving system commits the posting and the acknowledgement never reaches the sender. A real SQLite transaction commits in a separate database before the test injects the timeout. All invoices, suppliers and failures are synthetic. This experiment runs independently of the original application.

## Reproduce in a clean checkout

Python 3.11+ with SQLite 3.35+ is sufficient. There are no package downloads, accounts, API keys or model calls.

```sh
cd examples/erp_recovery
python -m unittest -v
python experiment.py --check
```

The check compares fresh measurements against [results.json](results.json). Each strategy starts with fresh local and receiver databases. Run `python experiment.py` for JSON output without the comparison.

## Fault schedule

Each strategy receives the same 100 unique invoices, in the same order. Seventy requests succeed immediately, ten time out before commit and twenty time out after commit. Five of those thirty invoices also have a temporary lookup outage, two before commit and three after. The client sees the same timeout in both cases. The experiment restores the read path and reopens the sender ledger for one more reconciliation pass.

### Final receiver audit

| Strategy | Write calls | Lookups | Confirmations | ERP rows | Extra rows | Missing invoices |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Retry once without a token | 130 | 0 | 100 | 120 | 20 | 0 |
| Retry once with a stable token | 130 | 0 | 100 | 100 | 0 | 0 |
| Look up first, retry with token if absent | 110 | 35 | 100 | 100 | 0 | 0 |
| Legacy lookup, no token support | 100 | 43 | 90 | 90 | 0 | 10 |

A confirmation is a receipt matched to the expected reference and amount. Extra rows count every posting beyond the first per business key. Missing invoices have no posting. The [audit](experiment.py) reads actual receiver rows independently of sender state.

**Do fewer writes mean less work?** Keyed retry sends 130 requests. Looking up first sends 110 writes plus 35 reads, or 145 requests. On this workload, the latter saves 20 write attempts at the cost of 35 reads and a delay. If write and read calls cost the same, keyed retry wins on request count. With linear per-call costs, lookup becomes cheaper only when a write costs more than 1.75 times a read. That calculation excludes waiting and operational overhead.

### What the final totals hide

| First pass | Confirmed | Unresolved | Rows already present | Missing |
| --- | ---: | ---: | ---: | ---: |
| Lookup with token support | 95 | 5 | 98 | 2 |
| Legacy lookup | 87 | 13 | 90 | 10 |

Of the five unresolved cases with token support, three already had a posting. The second pass recovered their receipts and posted the other two. In legacy mode, ten invoices still need human reconciliation. A zero-duplicate count alone can hide incomplete processing.

## Decision rule

1. Persist the business identity and amount before the first send. The identity includes tenant, supplier, year, invoice series and number. A changed total raises a conflict for the same identity.
2. After an ambiguous timeout, look up the reference. Accept exactly one matching amount. Quarantine multiple matches and discrepancies.
3. If lookup fails, leave the case unresolved. If it finds nothing, automatically retry only when the receiver atomically enforces the same key. Otherwise, reconcile manually.
4. Track unresolved cases alongside duplicate and missing records. The tests exercise separate concurrent sender claims and receiver writes with eight threads each.

## Limits

The injected fault rates are chosen for the experiment. Production rates and service levels remain unmeasured. The lookup is authoritative when available. The simulation assumes permanent tokens, trusted identifiers, one currency and no cancellation or correction workflow. It does not model stale replicas, expired keys, partial batches or worker scheduling. A real rollout would need explicit retention and replay rules, reconciliation ownership, access control, monitoring and a tested correction procedure.
