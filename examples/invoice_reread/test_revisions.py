"""Reproduce the two possible outcomes of a revised extraction in isolation."""
import unittest
from contextlib import closing

from workflow_engine.erp_dispatcher import (
    IdempotentWorkflowEngine, SimulatedErpWebhookServer, compute_idempotency_key,
)
from workflow_engine.schemas import IntakeEvent
from lab import decide, extract, documents, evaluate, euros


def invoice(event_id, base=10000, tax=2100, total=12100, doc='F-108'):
    return IntakeEvent(
        event_id=event_id, source_doc_id=doc, vendor='Alba Components SL',
        department='Purchasing', subtotal_eur=base / 100, vat_eur=tax / 100,
        total_eur=total / 100, extraction_confidence=0.97, raw_summary='Synthetic example'
    )


class SecondReading(unittest.TestCase):
    def test_missing_and_conflicting_rows(self):
        row = 'FACTURA 110.00 11.00 121.00'
        self.assertIsNone(extract([row, row])[1])
        self.assertIsNone(extract(['FACTURA 110.00 11.00 ?'])[1])
        self.assertEqual(decide([10000, 2100, 12100], None), 'review_missing')
        self.assertEqual(decide([10000, 2100, 12100], [10000, 2100, 12101]), 'review_missing')
        self.assertEqual(decide([10000, 2100, 12100], [11000, 1100, 12100]), 'review_change')

    def test_shared_error_can_pass(self):
        doc = next(documents())
        row = evaluate(doc, ['OFERTA 100.00 21.00 121.00', 'FACTURA 100.00 21.00 121.00'])
        self.assertEqual(row['decision'], 'agree')
        self.assertNotEqual(row['early']['posted'], [doc['invoice']])

    def test_order_and_control(self):
        for doc in documents():
            rows = ['OFERTA ' + ' '.join(map(euros, doc['offer'])),
                    'FACTURA ' + ' '.join(map(euros, doc['invoice']))]
            row = evaluate(doc, rows if doc['offer_first'] else rows[::-1])
            self.assertEqual(row['label']['posted'], [doc['invoice']])
            self.assertLessEqual(len(row['early']['posted']), 1)
            if row['decision'] == 'agree':
                self.assertEqual(row['early']['posted'], [doc['invoice']])

    def test_isolated_pairs(self):
        for case, new, same_key, expected, postings in [
            ('retry', invoice('B'), True, 'DUPLICATE_SKIPPED', 1),
            ('fresh upload', invoice('B', doc='F-109'), False, 'COMPLETED', 2),
            ('revised total', invoice('B', 11000, 2310, 13310), False, 'COMPLETED', 2),
            ('revised tax', invoice('B', 11000, 1100, 12100), True, 'DUPLICATE_SKIPPED', 1),
            ('inconsistent total', invoice('B', total=13310), False, 'DLQ_FAILED', 1),
        ]:
            with self.subTest(case=case):
                first = invoice('A')
                erp = SimulatedErpWebhookServer()
                flow = IdempotentWorkflowEngine(erp)
                with closing(flow.conn):
                    self.assertEqual(flow.process_event(first).state, 'COMPLETED')
                    self.assertEqual(compute_idempotency_key(first) == compute_idempotency_key(new), same_key)
                    second = flow.process_event(new)
                    self.assertEqual(second.state, expected)
                    self.assertEqual(len(erp.postings), postings)
                    print(case, second.state, len(erp.postings))


if __name__ == '__main__':
    unittest.main()
