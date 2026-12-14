# PDF, scan, XML · Evaluation plan before the OCR run

The original 150-event benchmark starts with extracted fields. Here we start one step earlier. The first invoice is already recorded. A second document is a **candidate** for that invoice. Can we recognize a copy, or should a person check it? Candidate retrieval, an actual ERP, production scans and changes to the FastAPI engine are outside this example.

## Input and reference decisions

Generate 48 pairs. The first arrival is a text PDF, parsed back with pypdf. Render the second arrival at 160 dpi and again at 72 dpi with Gaussian blur (radius 0.85 pixels). This yields **96 OCR calls on the same 48 pairs**. Tesseract reads grayscale pixels using English and Spanish. The application cannot access the underlying PDF text of the second arrival for OCR decisions. A separate generated XML version of that arrival provides a structured control. It uses a toy schema.

| Pair IDs | Second document | Expected business outcome |
| --- | --- | --- |
| 01–24 | Identical invoice | Recognize one bill |
| 25–28 | Different total | Review |
| 29–32 | Same total, different net and tax | Review |
| 33–36 | Different supplier | Two bills |
| 37–40 | Number without leading zeros, distinct by supplier convention here | Two bills |
| 41–48 | Missing invoice number, purchase order present | Review |

## Decisions and measurements

Compare different source IDs for separate uploads to the original event key. Compare a supplier + total shortcut with full agreement on buyer, supplier, year, series, exact invoice number, date, net, tax and total. Require nonnegative amounts in cents that reconcile. Never silently repair ambiguous digits. For the conservative OCR policy, disagreement or an incomplete read leads to review, including genuine second bills with untrusted identifiers. XML can distinguish the eight legitimate separate bills using trusted synthetic identifiers.

Report copies recognized out of 24, false merges out of 24 other pairs, review volume and unnecessary reviews separately per input channel. Report field agreement to diagnose errors. Do not select thresholds after observing results. These are engineering fixtures, not a population sample. No claims of general OCR accuracy or savings.
