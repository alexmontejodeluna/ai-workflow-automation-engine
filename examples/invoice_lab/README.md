# Invoice lab · From intake to an ERP posting

**[Probar demo · Launch in the browser](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/625f7ca8c638f08fe83083e0b608d691221aa4d1/examples/invoice_lab/web/index.html)**

Four Python projects share one synthetic invoice. Start with **retry**, replay the invoice and check the number of postings. Next switch to **support**. The access check stops the flow before classification. No external ERP, actual credentials, financial records or customer data are needed.

[Verified Qwen run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/48916690092) · [12 tests](test_pipeline.py) · [Browser parity check](verify_web.py)

The browser runs the exported classifier and the invoice rules locally. Access decisions and pseudonymised examples are fixtures exported by Python. The ambiguous case shows a labelled recording of the linked Ollama run. Open `web/index.html` offline, or follow the steps below for live Python.

## Reproduce the experiment

Use Python 3.11 or 3.12 in a clean virtual environment, from this directory.

```sh
python -m pip install -r requirements.txt
python bootstrap.py
python -m unittest -v
python pipeline.py
```

The bootstrap reads public source files from the exact commits in [sources.json](sources.json), checks Git blob IDs and keeps the original MIT licenses. It skips verified local copies. Tests include a loopback HTTP contract double. They do not measure language model quality.

### Optional real inference

Start [Ollama](https://ollama.com/download) locally. Then run

```sh
ollama pull qwen2.5:1.5b
python pipeline.py --ollama --require-ollama
```

The strict command fails if the model fails to generate tokens. Only the ambiguous, pseudonymised ticket reaches the local chat endpoint. The strict JSON enum can suggest a team. Every ambiguous case still goes to a human. No model is allowed to approve an invoice or submit SQL. An offline model, timeout or invalid result produces no recommendation.

## Interactive mode

```sh
python export.py
python verify_web.py
python serve.py
```

The optional parity check requires Node.js and compares 154 Python/browser outcomes, excluding the offline LLM note. The server binds to 127.0.0.1:8765 and only accepts a limited set of synthetic options. Start Ollama before serving to run a fresh inference when selecting **Solicitud ambigua**. Without Ollama, the user sees an explicit unavailable state.

## Design and limits

| Stage | What runs | Reason for stopping |
| --- | --- | --- |
| [Privacy](https://github.com/alexmontejodeluna/llm-dlp-eu-ai-act-gateway) | Replace detected email with a token. Block a nonfunctional test marker. | No downstream data when blocked. |
| [Data](https://github.com/alexmontejodeluna/enterprise-sql-rag-integration-api) | Fixed read-only SQL probe on a seeded SQLite database and hybrid retrieval of AP-01 with role filtering. | Both capabilities must be granted. A demo role switch is not authentication. |
| [Routing](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router) | TF-IDF and temperature-calibrated logistic regression on 900 synthetic training tickets and 300 calibration tickets, seed 2026. | Finance score below 0.80 or another predicted team. Optional Ollama suggestion. |
| [ERP](../../src/workflow_engine) | Validate amounts, supplier and extraction quality. Exercise the SQLite workflow and a simulated webhook. | Approval, duplicate suppression or dead-letter queue. |

The examples start with structured amounts in cents. VAT is a synthetic 21% calculation. Extraction quality is a scenario input, separate from the classifier score. Each run has an independent in-memory ledger. Replay tests sequential delivery within a single run. On the manual approval path, a failed ERP call goes directly to the dead-letter queue. The automatic path retries transient errors.

For production, bind roles to verified identity and use tenant isolation, a transactional outbox with a unique business key, idempotency at the receiver and reconciliation after ambiguous acknowledgements. Measure wrong postings, review burden, latency and cost on representative held-out data before enabling writes. No availability, savings or production accuracy are inferred from this lab.
