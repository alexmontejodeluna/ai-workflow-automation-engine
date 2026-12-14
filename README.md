# Enterprise AI Workflow Automation Engine (`ai-workflow-automation-engine`)

**[¿Dónde está la factura original? · Search the invoice archive](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/61b2a7585a425e32b4e418d9499034e5d99faf44/examples/invoice_search/index.html)** · [Code and evaluation](examples/invoice_search) · [Verified run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49187151818)

With one simulated digit error, a learned ranker put 8,244 of 8,247 originals first, compared with 7,075 for fixed rules. Try changing the amount as well to see why fewer alerts can mean more missed matches. Based on aggregated UCI Online Retail sales.

**[¿Una factura o dos? · Try the PDF and scan comparison](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/5566951bc908bd31740885c475e212febc6f6a6f/examples/invoice_formats/index.html)** · [Code and decision table](examples/invoice_formats) · [Tesseract run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49184901022) · [Replay and tests](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49185379896)

Open pair 31 and switch to supplier + total. Both entries show €157.30, but their tax breakdowns differ. Across 48 synthetic pairs this shortcut incorrectly merged 16. Comparing eight fields recognized 24 copies and sent the other 24 to review. This is a separate upstream experiment. The FastAPI ledger below still relies on the source ID, vendor and total.

**[Probar demo · Try the interactive invoice lab](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/625f7ca8c638f08fe83083e0b608d691221aa4d1/examples/invoice_lab/web/index.html)** · [Python implementation](examples/invoice_lab) · [Verified Ollama run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/48916690092)

Start with the temporary ERP failure. Select **Reenviar factura** to see two delivery attempts and one posting, then switch to **Soporte** to check access controls. The browser runs a trained classifier and invoice rules with synthetic inputs. The example uses a simulated ERP and a recorded Qwen suggestion. The Python version can call Ollama locally.

**[¿Es el mismo cliente? · CRM–ERP simulator](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/a267eabc3424a2535010f685c55f8cee90e74a6d/examples/crm_linkage/index.html)** · [Python, SQLite and results](examples/crm_linkage) · [Verified replay](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49066051547)

Match 2,000 synthetic CRM records against a partially populated ERP. Start at 20% missing and raise the cutoff from 0 to 2. Two incorrect links leave review when competing claims disappear. Compare this with keeping the initial conflicts in review.

**[What if the ERP commits but its reply never arrives?](examples/erp_recovery)** Four recovery strategies, 100 synthetic invoices each. Blind retries produced 20 extra postings. The legacy strategy avoided duplicates but left 10 invoices unresolved. [Inspect the measured results](examples/erp_recovery/results.json).

**[TarjetaLab · Try the payment QA demo](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/ca894122986d02ddebb787b57ca47e7a71e0c265/examples/tarjetalab/index.html)** · [Source and manual test matrix](examples/tarjetalab) · [12 passing tests](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49008841913)

Prepare synthetic checkout inputs for seven Stripe sandbox scenarios, including 3D Secure, insufficient funds and processing errors. The test suite checks 500 generated records and both export formats. This standalone companion runs in the browser without sending payment requests.

![Enterprise AI Workflow Automation Overview](assets/workflow_engine_overview.png)

## Why This Project Exists

Connecting AI extraction to internal ERP/CRM webhooks without durable workflow engineering causes silent operational damage:

- **Duplicate webhook redeliveries** post the same invoice twice into accounting.
- **Unvalidated LLM outputs** push arithmetic mismatches (`subtotal + VAT != total`) or unapproved suppliers directly to downstream systems.
- **Transient HTTP `503` timeouts** silently drop valid workflows, while high-value or low-confidence extractions need a **Human-in-the-Loop (HITL)** approval queue before posting.

**`ai-workflow-automation-engine`** wraps AI document intake behind a deterministic, Dockerized FastAPI workflow state machine backed by SQLite:

```text
Structured Intake Event
   │
   ├─► SHA-256 Idempotency Ledger (SQLite) ──► Seen key? ──► DUPLICATE_SKIPPED (0 double bookings)
   │
   ├─► Business-Rule & Confidence Gate
   │     ├─► Unknown Vendor / Arithmetic Mismatch / Bad Amount ──► Dead-Letter Queue (DLQ)
   │     └─► Total ≥ €10,000 or Confidence < 0.85               ──► HITL Approval Queue
   │
   └─► Bounded Retry Dispatcher (max_retries=3) ──► ERP Webhook
         ├─► 200 OK (1st try or retry recovery) ──► COMPLETED
         └─► Exhausted / 422                    ──► Dead-Letter Queue (replayable via /v1/dlq/replay)
```

---

## Verified 150-Event Operational Benchmark Results

Evaluated via `python -m workflow_engine.cli benchmark` (`90` routine STP · `20` duplicate webhook redeliveries · `15` transient ERP `503` faults · `10` permanent rule violations · `15` HITL high-value/low-confidence items):

| Architecture | Valid STP Completion | Duplicate ERP Postings | Invalid / Unapproved Postings | Transient 503 Recovery | DLQ Capture | HITL Intercept | Batch Rework Cost |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `naive_direct_webhook` | `85.7%` | `20` | `25` | `0.0%` | `0.0%` | `0.0%` | `€2,295` |
| `rules_only_no_idempotency` | `85.7%` | `20` | `0` | `0.0%` | `0.0%` | `100.0%` | `€1,170` |
| **`resilient_idempotent_engine`** | **`100.0%`** | **`0`** | **`0`** | **`100.0%`** | **`100.0%`** | **`100.0%`** | **`€0`** |

---

## Honest Limitations

- **Simulated ERP Webhook & Stream:** The 150-event stream and ERP webhook receiver (`SimulatedErpWebhookServer`) are deterministic offline fixtures designed for reproducible state-machine testing; production deployments should swap in PostgreSQL row-level locks (`INSERT ... ON CONFLICT DO NOTHING`) and an external message broker for horizontal multi-worker scaling.
- **Rework Cost Model:** Rework cost (`€45` per duplicate/bad ERP posting, `€18` per dropped transient event) is an illustrative operational parameter rather than an empirical accounting audit.

---

## Quickstart & Docker

### Run Locally + Benchmark + Pytest

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m workflow_engine.cli benchmark --out-dir outputs --chart assets/workflow_engine_overview.png
.venv\Scripts\python.exe -m pytest -v
```

### Run FastAPI Service

```bash
.venv\Scripts\python.exe -m workflow_engine.cli serve --host 127.0.0.1 --port 8092
```

### Docker

```bash
docker build -t ai-workflow-automation-engine .
docker run --rm -p 8092:8092 ai-workflow-automation-engine
```

| Endpoint | Purpose |
| --- | --- |
| `POST /v1/workflows/intake` | Submit structured workflow event with idempotent deduplication & routing |
| `GET /v1/workflows/approvals` | List pending/approved HITL items (`>= €10k` or low confidence) |
| `POST /v1/workflows/approvals/{workflow_id}/approve` | Approve & dispatch cleanly to ERP |
| `GET /v1/dlq` & `POST /v1/dlq/replay` | Inspect & replay failed items |
| `GET /v1/metrics` & `GET /healthz` | Ledger state counts & liveness |

---

## Author

**Alejandro Montejo de Luna** — AI Engineer | Data Analytics | Cybersecurity  
MIT License — see [LICENSE](LICENSE).
