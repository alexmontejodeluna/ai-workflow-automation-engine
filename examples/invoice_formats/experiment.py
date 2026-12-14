"""Replay the two OCR reads and a structured control. No external service."""
import argparse
import json
from pathlib import Path
import sys

from documents import Bill, HERE, batch
from policy import decide, fields, ledger_key

MODES = ("clear", "blur", "xml")
POLICIES = ("shortcut", "full")
NAMES = tuple(Bill.__annotations__)


def score(pairs, mode, strategy):
    table = {label: dict(one=0, review=0, two=0) for label in ("one", "review", "two")}
    for row in pairs:
        table[row["expected"]][row[mode][strategy]] += 1
    return dict(copies_found=table["one"]["one"],
                false_merges=table["review"]["one"] + table["two"]["one"],
                reviews=sum(v["review"] for v in table.values()),
                extra_reviews=table["one"]["review"] + table["two"]["review"],
                separate_bills=table["two"]["two"], matrix=table)


def evaluate(record):
    keys = {f"{i:02d}/{mode}" for i in range(1,49) for mode in MODES[:2]}
    if set(record["readings"]) != keys:
        raise ValueError("Expected 96 OCR records")
    pairs = []
    matches = {"same_source_id": 0, "new_source_id": 0}
    for r in batch():
        a = r["pdf"]
        pair = dict(id=r["id"], case=r["case"], expected=r["expected"], pdf=vars(a))
        if not a.valid():
            raise ValueError("Invalid reference invoice")
        for mode in MODES:
            structured = mode == "xml"
            b = (vars(r["xml"]) if structured else
                 fields(record["readings"][r["id"] + "/" + mode]["text"]))
            pair[mode] = dict(values=b, shortcut=decide(a, b, shortcut=True),
                              full=decide(a, b, trusted_ids=structured))
        # Isolate the source ID effect, holding vendor and EUR total constant.
        if r["expected"] == "one":
            b = r["xml"]
            source = "DOC-" + r["id"]
            original = ledger_key(source, a)
            matches["same_source_id"] += original == ledger_key(source, b)
            matches["new_source_id"] += original == ledger_key("SCAN-" + r["id"], b)
        pairs.append(pair)
    metrics = {m: {p: score(pairs, m, p) for p in POLICIES} for m in MODES}
    for mode in MODES[:2]:
        # A dash and an absent value both represent a missing number.
        metrics[mode]["field_differences"] = {
            k: sum(r[mode]["values"].get(k, "") != r["xml"]["values"][k] for r in pairs)
            for k in NAMES}
    summary = dict(engine=record["engine"], transcript=record["run"], pairs=len(pairs),
                   expected_copies=sum(r["expected"] == "one" for r in pairs),
                   original_key_matches=matches, metrics=metrics)
    return summary, pairs


def build(summary, pairs, template):
    data = json.dumps(dict(summary=summary, rows=pairs), ensure_ascii=False, separators=(",", ":"))
    if template.count("@@DATA@@") != 1:
        raise ValueError("Missing or repeated data placeholder")
    return template.replace("@@DATA@@", data.replace("<", "\\u003c"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--record", type=Path, default=HERE / "record.json")
    cli.add_argument("--out", type=Path, default=HERE)
    args = cli.parse_args()
    if args.record.resolve() != (HERE / "record.json").resolve() and args.out.resolve() == HERE:
        cli.error("Use --out NEW_DIRECTORY when evaluating a new run")
    report, pairs = evaluate(json.loads(args.record.read_text(encoding="utf-8")))
    print("INVOICE_SUMMARY", report["original_key_matches"])
    for mode in MODES:
        for policy in POLICIES:
            m = report["metrics"][mode][policy]
            print("INVOICE_SUMMARY", mode, policy, "recognized", m["copies_found"],
                  "false merges", m["false_merges"], "reviews", m["reviews"])
    html = build(report, pairs, (HERE / "view.html.in").read_text(encoding="utf-8"))
    args.out.mkdir(exist_ok=True, parents=True)
    for name, content in [("results.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n"),
                          ("index.html", html)]:
        path = args.out / name
        if args.check:
            if path.read_text(encoding="utf-8") != content:
                sys.exit("Out of date: " + name)
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
