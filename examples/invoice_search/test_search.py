from datetime import date, datetime
import json
from pathlib import Path
import random
import unittest

from evaluate import evaluate, train
from search import Document, Index, Ranker, evidence, masks, probes, rank, split, supported, typo
from source import aggregate

DAY = date(2011,7,1).toordinal()


def fixture():
    return [Document(str(563000+i), DAY + i//8 - 7, 100+i%7) for i in range(120)]


class RetrievalTests(unittest.TestCase):
    def test_bad_line_excludes_invoice(self):
        day = datetime(2011,2,1)
        rows = [(650000,2,day,3), (650000,-1,day,3), ("C635000",1,day,10),
                (650001,2,day,.335), (650001,1,day,.005), (650002,1,day,0)]
        self.assertEqual(aggregate(rows), ([Document("650001",day.toordinal(),68)],6))

    def test_multiday(self):
        self.assertEqual(aggregate([(630000,1,datetime(2011,1,d),8) for d in (1,2)])[0], [])

    def test_invalid_archive(self):
        for docs in ([Document("", DAY,100)], fixture()[:2]*2):
            with self.assertRaises(ValueError):
                Index(docs)
        for args in [("1234",DAY,100),("123456",DAY,0),("123456",DAY,2.1)]:
            with self.assertRaises(ValueError):
                Document(*args)

    def test_splits(self):
        earlier, stored, novel = split(fixture())
        self.assertEqual(max(d.day for d in earlier),DAY-1)
        self.assertEqual(min(d.day for d in stored+novel),DAY)
        self.assertTrue(stored and novel)
        self.assertEqual(len(set(earlier+stored+novel)),len(fixture()))
        self.assertEqual(split(reversed(fixture())),(earlier,stored,novel))

    def test_index_matches_exhaustive(self):
        rng = random.Random(2026)
        docs = [Document(str(n), DAY, rng.randint(1,80))
                for n in rng.sample(range(551000,552000),200)]
        idx = Index(docs)
        for doc in docs[:50]:
            for _, q in probes(doc):
                truth = {d.number for d in docs if d.pence == q.pence or
                         (q.number and sum(x!=y for x,y in zip(d.number,q.number)) <= 1)}
                self.assertEqual(set(dict(idx.candidates(q))),truth)

    def test_mask_preserves_positions(self):
        self.assertFalse(set(masks("123456")) & set(masks("234567")))
        self.assertEqual(len(set(masks("111111"))),6)

    def test_mutation_is_one_substitution(self):
        for doc in fixture():
            changed = typo(doc.number)
            self.assertEqual(doc.number[:3], changed[:3])
            self.assertEqual(sum(a!=b for a,b in zip(doc.number,changed)),1)

    def test_new_id_collision(self):
        a,b = Document("000007",DAY,100),Document("000008",DAY-3,99)
        q = Document("000008",DAY,100)
        self.assertEqual(evidence(q,a),("near",True,True))
        self.assertFalse(supported(evidence(q,b)))
        model = train(fixture())
        lists = rank(q,Index([a,b]).candidates(q),model)
        self.assertEqual(lists["id"],[b.number])
        self.assertEqual(lists["gate"],[a.number])

    def test_no_match_no_invention(self):
        q = Document("",DAY,3200)
        self.assertEqual(Index(fixture()).candidates(q),[])
        self.assertFalse(supported(("missing", False, True)))

    def test_rank_ties(self):
        docs = [Document("210005",DAY,63),Document("210002",DAY,63)]
        q = Document("",DAY,63)
        candidates = Index(docs).candidates(q)
        self.assertEqual(rank(q, candidates[::-1], train(fixture()))["gate"],["210002","210005"])

    def test_untrained(self):
        with self.assertRaises(ValueError):
            Ranker().score(("missing",False,True))

    def test_repeatable(self):
        a = evaluate(fixture())
        self.assertEqual(a,evaluate(list(reversed(fixture()))))
        self.assertEqual(a["scenarios"]["blind"]["reachable"],0)

    def test_day_and_amount_filter(self):
        a,b,c = Document("000007",DAY,100), Document("000008",DAY,101), Document("000009",DAY-1,100)
        idx = Index([a,b,c])
        q = Document("000008",DAY,100)
        result = rank(q,idx.candidates(q),train(fixture()))
        self.assertEqual(result["strict"],[a.number])
        self.assertEqual(set(result["gate"]),{a.number,b.number,c.number})

    def test_amount_corruption_excludes_original(self):
        docs = fixture()
        model,idx = train(docs),Index(docs)
        for doc in docs[:20]:
            q = dict(probes(doc))["double"]
            self.assertNotIn(doc.number,rank(q,idx.candidates(q),model)["strict"])

    def test_public_report(self):
        report = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(report["data"]["invoices"],sum(report[k] for k in ("train","archive","new")))
        for key,row in report["scenarios"].items():
            self.assertEqual(row["n"],report["new" if key=="new" else "archive"])
            for name,m in row["methods"].items():
                self.assertEqual(sorted(m["hit"]),m["hit"])
                self.assertLessEqual(m["hit"][-1],row["reachable"])
                self.assertLessEqual(m["alerts"],row["n"])
                self.assertEqual(m["alerts"],m["shown"][0])
                for i,k in enumerate(report["k"]):
                    self.assertLessEqual(m["shown"][i],m["alerts"]*k)
                    self.assertLessEqual(m["hit"][i],m["alerts"])
            self.assertLessEqual(row["methods"]["gate"]["alerts"],row["methods"]["model"]["alerts"])
            self.assertEqual(row["reachable"],0 if key in ("new","blind") else row["n"])
