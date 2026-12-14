import json
import unittest

from capture import capture
from documents import HERE, batch, cents, parse_xml, xml_bytes
from experiment import evaluate, build
from policy import decide, fields, ledger_key


class InvoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((HERE / "record.json").read_text(encoding="utf-8"))
        cls.rows = list(batch())
        cls.a = cls.rows[0]["pdf"]
        cls.report, cls.pairs = evaluate(cls.record)

    def test_renderer_and_labels(self):
        self.assertEqual(len(self.rows), 48)
        for row in self.rows:
            self.assertTrue(row["pdf"].valid())
            self.assertNotEqual(*row["hashes"])
            self.assertEqual(row["pdf"].number, fields("\n".join(row["header"]))["number"])
            self.assertEqual(row["xml"], parse_xml(xml_bytes(row["xml"])))

    def test_original_engine_uses_source(self):
        self.assertEqual(ledger_key(" id-8 ", self.a), ledger_key("ID-8", self.a))
        self.assertNotEqual(ledger_key("ID-8", self.a), ledger_key("UPLOAD-9", self.a))
        self.assertEqual(self.report["original_key_matches"], {"same_source_id":24,"new_source_id":0})

    def test_cents(self):
        self.assertEqual(cents("157,30"), 15730)
        for text in ("157.301", "157", "1.200,00", "-1.00", "1O.OO"):
            with self.assertRaises(ValueError):
                cents(text)

    def test_order_is_not_invoice(self):
        for text in ("Pedido: 003", "Order: 42\nInvoice: -", "Factura: 01\nInvoice: 01",
                     "Invoice: 11\nInvoice: 22\nInvoice: 11"):
            self.assertNotIn("number", fields(text))

    def test_ocr_digit_substitution(self):
        for n in ("0000I", "00002", "1", ""):
            self.assertEqual(decide(self.a, dict(vars(self.a), number=n)), "review")

    def test_different_year_same_number(self):
        d = dict(vars(self.a), issued="2027-03-01")
        self.assertEqual(decide(self.a, d, trusted_ids=True), "two")
        self.assertEqual(decide(self.a, d), "review")

    def test_date_discrepancy(self):
        d = dict(vars(self.a), issued="2026-03-02")
        self.assertEqual(decide(self.a, d, trusted_ids=True), "review")

    def test_malformed_fields(self):
        for change in (dict(total=0),dict(net=1500),dict(tax=True),dict(number=None),
                       dict(issued="2026-02-31"),dict(supplier=""),dict(other=10)):
            self.assertEqual(decide(self.a, dict(vars(self.a), **change), trusted_ids=True), "review")

    def test_equal_totals_different_tax(self):
        r = self.pairs[30]
        self.assertEqual(r["pdf"]["total"], r["clear"]["values"]["total"])
        self.assertNotEqual(r["pdf"]["tax"], r["clear"]["values"]["tax"])
        self.assertEqual(r["clear"]["shortcut"], "one")
        self.assertEqual(r["clear"]["full"], "review")

    def test_distinct_series_and_suppliers(self):
        for change in (dict(series="B"), dict(supplier="SUP-7"), dict(buyer="ORG-9")):
            d = dict(vars(self.a), **change)
            self.assertEqual(decide(self.a, d), "review")
            self.assertEqual(decide(self.a, d, trusted_ids=True), "two")

    def test_structured_control(self):
        for r in self.pairs:
            self.assertEqual(r["xml"]["full"], r["expected"])

    def test_ocr_decision_counts(self):
        for mode in ("clear", "blur"):
            m = self.report["metrics"][mode]
            self.assertEqual(m["shortcut"]["false_merges"], 16)
            self.assertEqual(m["full"]["copies_found"], 24)
            self.assertEqual(m["full"]["false_merges"], 0)
            self.assertEqual(m["full"]["extra_reviews"], 8)
            self.assertEqual(m["full"]["reviews"], 24)

    def test_transcript_rebuild(self):
        lines = ["OCR_VERSION " + self.record["engine"]]
        for k,r in self.record["readings"].items():
            pair_id, mode = k.split("/")
            lines.append("OCR_ROW " + json.dumps(dict(id=pair_id, mode=mode, **r)))
        args = (self.record["commit"], self.record["run"])
        self.assertEqual(capture(lines, *args), self.record)
        for invalid in (lines[:-1], lines + lines[-1:]):
            with self.assertRaises(ValueError):
                capture(invalid, *args)

    def test_embedded_json(self):
        self.assertNotIn("</script>", build({}, ["</script>"], "@@DATA@@"))
