# Invoice candidate search · evaluation plan

**Question.** How many records should a reviewer see when an extracted invoice number may be wrong? This is a read-only candidate search. No document is merged, approved or posted.

**Source.** Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The source is sales at one UK retailer. We aggregate line quantities times unit prices by six-digit transaction number, round once to pence, and exclude cancellations, invalid quantities, negative prices, multi-day records and non-positive totals. Only number, day and computed amount enter the index. The workbook is downloaded in CI. Customer ID and description are never used as features or published.

**Time and partitions.** Fit a categorical naive Bayes ranker on candidates from the period before 1 July 2011. Build a disjoint frozen search index from later documents, withholding about 20% by stable hash as clean first arrivals. Search the whole frozen archive at once, including records from later days within that slice. This is a snapshot experiment, not an online simulation. Earlier rows never enter the later archive.

**Probes.** Each indexed document yields a clean query, one changed digit in the last three positions, an absent number, and one changed digit plus £1 added. The same four perturbation types are used during training. A fifth stress test hides the number and adds £1. It is intentionally unreachable by either index. The invoice date stays correct. The errors and repeat deliveries are simulated. No duplicate labels, scanned images, supplier mix or error prevalence are inferred from the source.

**Compared policies.** Retrieve by exact pence OR at most one substituted digit via positional masks. Compare exact ID alone, a fixed score (3 for an identical number or 1 for a near number, 2 each for same day and same total), naive Bayes with add-one smoothing on the three categorical signals, and the same model with at least two supporting signals. A near number is one signal. Order ties by the archive number. No raw number, date or price is a model feature.

**Report.** At 1, 3 and 5 results count targets retrieved and rows displayed. Report the full candidate pool, misses before ranking, exact-number collisions and first-arrival queries with a suggested match. A suggestion on a first arrival is a false alert, not an erroneous payment. Keep conditions separate. No overall accuracy across a fabricated mix. No threshold tuning on the later slice.

**Limits.** Real supplier numbering conventions, metadata errors, duplicate discovery at different merchants, human decisions and actual review times are untested. This is a transfer exercise on retail transactions, not supplier accounting data.
