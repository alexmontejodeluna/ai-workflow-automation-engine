"""Static snapshot retrieval experiment. No candidate pair is supplied to search."""
import argparse
import json
from pathlib import Path

from search import Index, Ranker, split, probes, rank, Document
from source import load

METHODS = ("id", "rules", "model", "gate", "strict")
CASES = ("clean", "digit", "missing", "double", "blind", "new")
K = (1, 3, 5)


def train(docs):
    idx, model = Index(docs), Ranker()
    for doc in docs:
        for _, q in probes(doc):
            for number, features in idx.candidates(q):
                model.observe(features, number == doc.number)
    return model


def evaluate(docs):
    early, stored, novel = split(docs)
    if not early or not stored or not novel:
        raise ValueError("Empty partition")
    model = train(early)
    idx = Index(stored)
    summary = {}
    for case in CASES:
        summary[case] = dict(n=0, pool=0, reachable=0, max_pool=0, wrong_id=0,
                             methods={m:dict(hit=[0,0,0], shown=[0,0,0], alerts=0)
                                      for m in METHODS})
    examples = {}

    def record(case, q, target):
        pool = idx.candidates(q)
        lists = rank(q, pool, model)
        row = summary[case]
        row["n"] += 1
        row["pool"] += len(pool)
        row["max_pool"] = max(row["max_pool"], len(pool))
        row["reachable"] += any(n == target for n,_ in pool)
        row["wrong_id"] += bool(lists["id"] and lists["id"][0] != target)
        for method, candidates in lists.items():
            m = row["methods"][method]
            m["alerts"] += int(bool(candidates))
            for i, size in enumerate(K):
                m["hit"][i] += target in candidates[:size]
                m["shown"][i] += min(size, len(candidates))
        # Display evidence patterns only. No raw identifiers, dates or amounts.
        label = None
        if case == "digit" and lists["id"] and target in lists["gate"][:3]:
            label = "collision"
        if case == "double" and target in lists["gate"][1:3]:
            label = "second_or_third"
        if case == "new" and lists["gate"]:
            label = "false_alert"
        if case == "missing" and target not in lists["gate"][:3]:
            label = "crowded"
        if label and label not in examples:
            f = dict(pool)
            examples[label] = dict(case=case, pool=len(pool),
                order={m:[[*f[n], n==target] for n in ids[:5]] for m,ids in lists.items()})

    for doc in stored:
        for case,q in probes(doc):
            record(case, q, doc.number)
        record("blind", Document("", doc.day, doc.pence+100), doc.number)
    for doc in novel:
        record("new", doc, None)
    return dict(train=len(early), archive=len(stored), new=len(novel),
                train_pairs=model.totals, k=list(K), scenarios=summary, examples=examples)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("archive", type=Path)
    cli.add_argument("--check", type=Path)
    args = cli.parse_args()
    documents, data = load(args.archive)
    report = dict(data=data, **evaluate(documents))
    print("ARCHIVE_METRIC", data, report["train"], report["archive"], report["new"])
    for name,r in report["scenarios"].items():
        print("ARCHIVE_METRIC", name, r["n"], r["wrong_id"], r["methods"]["strict"])
    print("SEARCH_RECORD", json.dumps(report, separators=(",", ":"), sort_keys=True))
    if args.check and json.loads(args.check.read_text(encoding="utf-8")) != report:
        raise SystemExit("Results differ. Compare source digest and protocol.")
