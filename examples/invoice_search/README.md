# ¿Dónde está la factura original? · Invoice candidate retrieval

**[Probar el simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/61b2a7585a425e32b4e418d9499034e5d99faf44/examples/invoice_search/index.html)** · [Initial run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49186681418) · [Filter experiment](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49186911498) · [Full verification](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49187151818)

En la [prueba anterior con OCR](../invoice_formats) los pares ya estaban elegidos. Aquí el buscador tiene que encontrar el original entre **8.247 operaciones**. Cambia de *Modelo · Dos señales* a *Modelo · Día e importe*. Después selecciona *Un dígito cambiado y una libra más*. La misma restricción que reduce las falsas alertas también elimina el documento buscado.

## English summary

An invoice reviewer needs a shortlist. A false alert on a new document still takes attention. On this snapshot, I would keep wider search available on demand, use the stricter rule only as a **candidate for a quiet pilot**, and avoid any automatic merge. Measure actual review time and missed cases before deciding how much to automate.

### Results at a limit of three candidates

| Method | One digit changed, original found / 8,247 | Rows offered across those searches | One digit and +£1, found / 8,247 | False alerts / 2,053 new arrivals |
| --- | ---: | ---: | ---: | ---: |
| Exact number | 0 | 3,603 | 0 | 0 |
| Fixed score | 8,247 | 24,730 | 5,120 | 2,053 |
| Naive Bayes | 8,247 | 24,730 | 5,167 | 2,053 |
| Naive Bayes + two signals | 8,247 | 20,122 | 5,167 | 2,049 |
| Naive Bayes + day and amount¹ | 8,247 | 8,295 | 0 | 13 |

¹ [Exploratory follow-up](FOLLOWUP.md) on the same evaluation records after seeing the initial results. The drop to 13 alerts needs testing on untouched data. A day-and-amount filter **necessarily** loses every true match when the amount changes. No method is authorised to approve a transaction.

- **Where learning helped.** With one result and a changed digit, the learned ordering found 8,244 originals vs 7,075 with fixed weights. At three results both found all 8,247. Exact-number search returned a different transaction on 3,603 of those queries.
- **Where search fails before ranking.** Hide the number and add £1 and neither index can include the original. No ranking adjustment can recover a row outside the candidate pool.
- **What the counts mean.** Each query with any suggestion on a genuinely withheld first arrival counts once as a false alert. Suggested rows count list entries, not people, minutes or payments. The clean first-arrival control is fixed across all five query conditions. [All counts and anonymised evidence patterns](results.json) · [Evaluation plan](PROTOCOL.md).

## Data and method

Adapted from Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 541,909 source lines come from a single UK retailer. They are sales records. We simulate duplicate queries and number/amount errors on top of them. There are no labelled supplier duplicates or real OCR error rates here.

1. Aggregate eligible lines into 19,959 transactions. Keep the six-digit number, day and computed basket value in pence. No customer fields in the index, browser or logs.
2. Train a categorical naive Bayes ranker on 9,659 transactions before July 2011. Generate synthetic probes, compare each candidate to its known source and learn the relative evidence for match versus non-match. Inputs are number agreement, same date and same total. Scores are used for ordering only.
3. Build a disjoint archive of 8,247 later transactions. Withhold another 2,053 as first arrivals. Search the static snapshot, which may contain rows later than a query date. The date is always correct in these simulations.
4. Look up exact amounts and six positional digit masks. Take the union. Rank by fixed points or learned evidence. Break ties in ascending transaction number. The two-signal gate treats numbers one digit apart as supporting evidence. The strict gate requires equal date and amount.
5. Check limits of 1, 3 and 5, including a clean repeat, a missing number and a stress condition. Conditions reuse the same originals. They are not independent samples and their mix is not a forecast.

## Run locally

From this directory with Python 3.12 and Node 20+:

```sh
python -m unittest -v
python build.py --check
node check.cjs
```

Open [index.html](index.html) locally to explore the saved results. To reproduce from the public workbook:

```sh
python -m pip install openpyxl==3.1.5
curl -fsSL 'https://archive.ics.uci.edu/static/public/352/online+retail.zip' -o retail.zip
python evaluate.py retail.zip --check results.json
```

The [workflow](../../.github/workflows/invoice-search.yml) downloads the workbook in a temporary environment and checks the aggregate results, including the archive digest. The repository stores neither the source workbook nor individual transaction records.

## Read-only SQLite example

[lookup.py](lookup.py) accepts a local SQLite table or view named `invoice_snapshot` with columns `scope TEXT, number TEXT, issued TEXT, pence INTEGER`. Supply a trusted scope representing one authorised company, merchant, currency and numbering scheme. The host application must enforce permissions before calling this adapter. Use unique six-digit numbers, ISO dates and positive integer pence.

```sh
python lookup.py demo.sqlite A 2026-03-03 15730 --number 000043 --policy strict --limit 3
python -m unittest test_lookup -v
```

The first command assumes an existing snapshot. The second creates a temporary fixture and checks scope, ordering, limits, missing databases and preservation of the file. The adapter uses **fixed weights** to avoid carrying a retail-trained model into another organisation. The measured learned results above belong to the Python benchmark. A response of `no_suggestion` never approves a posting. Build once per scope with `open_archive`, reuse the index and refresh it when the source changes.

[Input aggregation](source.py) · [Search and scoring](search.py) · [Experiment](evaluate.py) · [Test cases](test_search.py)
