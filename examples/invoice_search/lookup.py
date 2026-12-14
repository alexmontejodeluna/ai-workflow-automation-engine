"""Read-only SQLite integration example. Returns suggestions, never posting instructions."""
import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3

from search import Document, Index, rules, supported


def open_archive(path: Path, scope: str):
    """Build a snapshot once per authorised scope, not once per query."""
    if not scope.strip():
        raise ValueError("An authorised archive scope is required")
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        rows = db.execute("""SELECT number, issued, pence FROM invoice_snapshot
                             WHERE scope = ? ORDER BY number""", (scope,))
        docs = [Document(n, date.fromisoformat(d).toordinal(), p) for n,d,p in rows]
    if not docs:
        raise ValueError("Empty archive scope")
    return Index(docs)


def suggest(index, query, *, limit=3, policy="strict"):
    if limit not in (1,3,5) or policy not in ("strict", "gate"):
        raise ValueError("Use a supported filter and result limit")
    candidates = index.candidates(query)
    ordered = sorted(candidates, key=lambda x: (-rules(x[1]), x[0]))
    out = []
    for number, f in ordered:
        eligible = (f[1] and f[2]) if policy == "strict" else supported(f)
        if eligible:
            out.append(dict(reference=number, number_match=f[0], same_day=f[1], same_amount=f[2]))
            if len(out) == limit:
                break
    return dict(candidates=out, action="review" if out else "no_suggestion")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("database", type=Path)
    cli.add_argument("scope")
    cli.add_argument("day", type=date.fromisoformat)
    cli.add_argument("pence", type=int)
    cli.add_argument("--number", default="")
    cli.add_argument("--policy", choices=("strict", "gate"), default="strict")
    cli.add_argument("--limit", type=int, choices=(1,3,5), default=3)
    args = cli.parse_args()
    idx = open_archive(args.database, args.scope)
    q = Document(args.number, args.day.toordinal(), args.pence)
    print(json.dumps(suggest(idx, q, limit=args.limit, policy=args.policy), indent=2))
