"""Read the two synthetic FEBRL files from a pinned wheel, without importing it."""
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
from contextlib import closing

from staging import stage
from audit import audit
import zipfile
from pathlib import Path

from linkage import GRID, choose, fit, measure, project, propose, rank

SHA = "7ca404ab30435ea4b0ae2eda411f8dcc3c48186e152d3ca91fb525e8f6c0fd63"
RATES = (0, 10, 20, 40)
POLICIES = ("first", "exact", *GRID)


def opaque(prefix, key):
    return hashlib.sha256(f"{prefix}:{key}".encode()).hexdigest()


def read_table(archive, letter):
    name, = [f for f in archive.namelist()
             if f.lower().endswith(f"/dataset4{letter}.csv")]
    data = {}
    raw = archive.read(name).decode("utf-8-sig")
    for record in csv.DictReader(io.StringIO(raw), skipinitialspace=True):
        entity = re.fullmatch(r"rec-(\d+)-.+", record["rec_id"].strip()).group(1)
        if entity in data:
            raise ValueError("Duplicate key in source")
        data[entity] = project(record)
    return data


def load(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected wheel digest")
    with zipfile.ZipFile(path) as archive:
        a, b = [read_table(archive, letter) for letter in "ab"]
    if len(a) != 5000 or a.keys() != b.keys():
        raise ValueError("Expected 5,000 FEBRL pairs")
    return a, b


def partitions(ids):
    ordered = sorted(ids, key=lambda x: opaque("split-v1", x))
    return ordered[:2000], ordered[2000:3000], ordered[3000:]


def cohort(a, b, ids, missing):
    hide = len(ids) * missing // 100
    omitted = set(sorted(ids, key=lambda x: opaque("mask-v1", x))[:hide])
    erp = {opaque("ERP", i): a[i] for i in ids if i not in omitted}
    crm = {opaque("CRM", i): b[i] for i in ids}
    truth = {opaque("CRM", i): opaque("ERP", i) for i in ids}
    return crm, erp, truth


def evaluate(data, model, stage_limit=None, diagnostics=None):
    crm, erp, truth = data
    leaders = rank(crm, erp, model)
    if diagnostics is not None:
        diagnostics.update(audit(leaders, truth, erp))
    if stage_limit is not None:
        proposed = propose(leaders, stage_limit)
        with closing(sqlite3.connect(":memory:")) as db:
            if stage(db, "demo", proposed) != len(crm) or stage(db, "demo", proposed) != 0:
                raise RuntimeError("Staging replay failed")
            stored = dict(db.execute("SELECT source_key, target_key FROM proposals"))
            if stored != proposed:
                raise RuntimeError("Stored decisions differ from proposals")
    return {p: measure(propose(leaders, p), truth, erp) for p in POLICIES}


def run(a, b):
    training, validation, holdout = partitions(a)
    model, counts = fit(*cohort(a, b, training, 0))
    dev = evaluate(cohort(a, b, validation, 20), model)
    limit = choose(dev)
    report = {"fit_pairs": counts, "threshold": limit, "validation": dev[limit],
              "validation_n": len(validation), "n": len(holdout), "scenarios": {}}
    report["posthoc"] = {}
    for rate in RATES:
        extra = {}
        result = evaluate(cohort(a, b, holdout, rate), model, limit, extra)
        report["posthoc"][str(rate)] = extra
        report["scenarios"][str(rate)] = {str(k): v for k, v in result.items()}
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("wheel", type=Path)
    cli.add_argument("--save", type=Path)
    cli.add_argument("--verify", type=Path)
    args = cli.parse_args()
    report = run(*load(args.wheel))
    print("REPORT", json.dumps({k: v for k, v in report.items() if k not in ("scenarios", "posthoc")}))
    for rate, data in report["scenarios"].items():
        print("AUDIT", rate, json.dumps(report["posthoc"][rate], separators=(",", ":")))
        print("ROW", rate, json.dumps(data, separators=(",", ":")))
        print("SUMMARY", rate, data["first"], data["exact"], data[str(report["threshold"])])
    if args.save:
        args.save.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.verify:
        if report != json.loads(args.verify.read_text(encoding="utf-8")):
            raise SystemExit("Results differ from the published evaluation")
        print("VERIFIED all scenarios and policies")
