# ¿Una factura o dos? · Matching a PDF to its scan

**[Probar el simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/5566951bc908bd31740885c475e212febc6f6a6f/examples/invoice_formats/index.html)** · [OCR run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49184901022) · [Test run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49185379896) · [Predefined protocol](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/blob/eb3a91150e72ddd81bf6beba448ff8fd26e3a53d/examples/invoice_formats/PROTOCOL.md)

Abre el **par 31**. En ambos documentos el total es de **157,30 €**. Cambia la regla de *Ocho campos* a *Proveedor + total*. El segundo criterio descartaría un documento aunque su base y su IVA difieran en un euro. Prueba también el par 37. Para este proveedor ficticio, `00037` y `37` son números distintos.

## What happens before the second posting?

The [original ledger](../../src/workflow_engine/erp_dispatcher.py) hashes a normalized source document ID, vendor and total amount. We call that actual key function on 24 pairs of copies. Keeping all three fields stable produces **24 matching keys**. Assigning a fresh ID to the second upload, with vendor and total fixed, produces **zero**. These are key comparisons. The [150-event benchmark](../../README.md) measures redelivery after extraction.

This separate experiment asks whether a **previously selected pair** can be consolidated upstream. The original PDF is on file. The second arrival is either a synthetic scan (pixels read by Tesseract 5.3.4) or a structured control. The example makes a decision without sending anything to the ERP.

| Second input and policy | Copies identified / 24 | Incorrect merges / 24 other pairs | Reviews / 48 | Extra reviews | Distinct pairs automatically resolved |
|---|---:|---:|---:|---:|---:|
| 160 dpi • supplier + total | 24 | 16 | 8 | 4 | 0 |
| 160 dpi • all eight fields | 24 | 0 | 24 | 8 | 0 |
| 72 dpi + blur • supplier + total | 24 | 16 | 8 | 4 | 0 |
| 72 dpi + blur • all eight fields | 24 | 0 | 24 | 8 | 0 |
| XML • all fields, trusted IDs | 24 | 0 | 16 | 0 | 8 |

**Where did the 16 incorrect merges come from?** Four pairs have the same gross total but a different net/tax breakdown, four have meaningful leading zeros, and eight have a missing invoice number. The supplier and gross total agree in every one of them.

**The cost of caution.** Full matching checks buyer, supplier, series, invoice number as a string, issue date, net, tax and total. Both sets of amounts must reconcile in integer cents. A difference or missing field on a scan holds the second arrival. This includes eight genuinely separate bills. A review is extra if a person would have been unnecessary with perfect knowledge of the pair. Even a safe hold takes someone's time.

**Why XML differs.** The XML control assumes authoritative identifiers and a known numbering contract (buyer, supplier, year, series and literal number). A new identity can be accepted as distinct there. That trust assumption drives the reduction in review volume. A different file extension alone cannot establish identity.

## Reproduce from a checkout

Use Python 3.12 and Node.js 20+ from this directory. The checked-in [transcript](record.json) contains both OCR readings per case and the SHA-256 digest of every input PNG. The [results](results.json) include confusion matrices and field comparisons. No credentials or OCR installation are required for replay.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python experiment.py --check
node check.cjs
python scan.py --sample clear --case 31
```

Open [index.html](index.html) locally to explore all 48 pairs. To run OCR again on Ubuntu with English and Spanish language packs, use the [workflow](../../.github/workflows/invoice-formats.yml) or:

```sh
sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa
python scan.py > fresh.log
python capture.py fresh.log > fresh.json
python experiment.py --record fresh.json --out fresh
```

The fresh output goes to a separate directory. Consult its results.json for your own measurements. The explanatory notes in the viewer describe the published run. Renderer builds, font substitution, trained data, platform and OCR versions can change PNG digests or readings. The viewer replays saved field values. It does not submit documents or run live OCR.

## Scope

- 48 synthetic pairs and two renderings of the same second document per pair. The 96 reads are repeated conditions, not 96 independent invoices.
- Four simple layouts in Spanish and English. The evaluated fields agreed with the structured control in both conditions. This test did not expose a quality difference. Real paper, skew, stamps, handwriting, cropped pages and unfamiliar layouts remain untested.
- Missing numbers are intentional. The parser ignores the purchase order and does not infer a replacement. A digit error yielding a different number goes to review. A wrong read that happens to match a different existing invoice is still a risk.
- Candidates are given. Retrieval across an open ledger, supplier resolution, currency conversion, credit notes, legal checks and posting are outside this experiment. The XML schema is illustrative. The arithmetic check does not validate any tax rate.
- [Generator and parsers](documents.py) · [Rasterization and OCR](scan.py) · [Policy](policy.py) · [Evaluation](experiment.py) · [Tests](test_formats.py)
