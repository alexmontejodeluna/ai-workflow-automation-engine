# Follow-up · eligibility for a review alert

The [initial run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49186681418) with the [original protocol](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/blob/162971d0aebac374249cd4c85ed83b041120ee79/examples/invoice_search/PROTOCOL.md) raised an alert on 2,049 of 2,053 unseen transactions with the two-signal gate. A nearby number and the same date can occur together during busy sales days.

**Exploratory change after seeing results.** Keep the trained order. Require the exact day and exact amount to show a candidate. Repeat every condition on the **same test data**, including the amount perturbation where this rule will necessarily hide the true match. This is a sensitivity analysis. It is not independent validation or an automatic posting rule.

A reasonable next step is to re-evaluate on untouched supplier data with real extraction errors and reviewer labels. Keep candidate retrieval available for manual search even when no automatic alert is shown.
