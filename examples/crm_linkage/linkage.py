"""Offline customer linkage. Only the evaluator sees which records belong together."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log2
from unicodedata import normalize

FIELDS = ("given_name", "surname", "postcode", "address_1", "suburb")
LEVELS = ("missing", "exact", "similar", "different")
GRID = tuple(range(-4, 25, 2)) + (1000,)  # last value means defer everything
MIN_GAP = 3.0


def clean(text):
    return " ".join(normalize("NFKC", text or "").casefold().split())


def project(raw):
    """The input ID, birth date, national identifier, etc. never enter a feature."""
    return tuple(clean(raw[name]) for name in FIELDS)


def compare(a, b):
    if not a or not b:
        return "missing"
    if a == b:
        return "exact"
    x = set(zip(a, a[1:]))
    y = set(zip(b, b[1:]))
    if x and y and 2 * len(x & y) >= 0.6 * (len(x) + len(y)):
        return "similar"
    return "different"


def features(row, other):
    return tuple(compare(a, b) for a, b in zip(row, other, strict=True))


def pairs(queries, directory):
    """Block on any exact, present field. Never compare two blanks as evidence."""
    index = defaultdict(set)
    for ref, row in directory.items():
        for key in enumerate(row):
            if key[1]:
                index[key].add(ref)
    for src, row in queries.items():
        options = set()
        for key in enumerate(row):
            options.update(index.get(key, ()))
        for ref in sorted(options):
            yield src, ref, features(row, directory[ref])


def fit(queries, directory, truth):
    """Learn smoothed match vs non-match log likelihood ratios on blocked pairs."""
    count = [Counter(), Counter()]
    n = [0, 0]
    for src, ref, values in pairs(queries, directory):
        group = int(truth[src] == ref)
        count[group].update(enumerate(values))
        n[group] += 1
    if min(n) == 0:
        raise ValueError("Both classes required")
    table = {}
    for i in range(len(FIELDS)):
        for level in LEVELS:
            p = [(count[j][i, level] + 1) / (n[j] + len(LEVELS)) for j in (0, 1)]
            table[i, level] = log2(p[1] / p[0])
    return table, n


@dataclass(frozen=True)
class Rank:
    best: str | None = None
    score: float = float("-inf")
    gap: float = 0.0
    exact: str | None = None


def rank(queries, directory, model):
    scores = defaultdict(list)
    exact = defaultdict(list)
    for src, ref, values in pairs(queries, directory):
        score = sum(model[k] for k in enumerate(values))
        scores[src].append((score, ref))
        if values[:3] == ("exact",) * 3:
            exact[src].append(ref)
    leaders = {}
    for src in queries:
        items = sorted(scores[src], reverse=True)
        if not items:
            leaders[src] = Rank()
            continue
        top, ref = items[0]
        margin = top - items[1][0] if len(items) > 1 else float("inf")
        key = exact[src][0] if len(exact[src]) == 1 else None
        leaders[src] = Rank(ref, top, margin, key)
    return leaders


def propose(leaders, policy):
    """Return one decision per CRM row. None always means manual review."""
    if policy == "first":
        return {s: r.best for s, r in leaders.items()}
    if policy == "exact":
        choices = {s: r.exact for s, r in leaders.items()}
    elif policy in GRID:
        choices = {
            s: r.best if r.score >= policy and r.gap >= MIN_GAP and policy != 1000 else None
            for s, r in leaders.items()
        }
    else:
        raise ValueError("Unknown policy")
    # Two sources claiming the same reference go to review together.
    uses = Counter(choices.values())
    return {s: ref if uses[ref] == 1 else None for s, ref in choices.items()}


def measure(decisions, truth, known):
    if decisions.keys() != truth.keys():
        raise ValueError("Missing or unexpected CRM decisions")
    correct = wrong = wrong_absent = skipped = skipped_known = 0
    for src, ref in decisions.items():
        exists = truth[src] in known
        if ref is None:
            skipped += 1
            skipped_known += exists
        elif ref not in known:
            raise ValueError("Reference outside current ERP")
        elif ref == truth[src]:
            correct += 1
        else:
            wrong += 1
            wrong_absent += not exists
    return dict(correct=correct, wrong=wrong, review=skipped,
                wrong_absent=wrong_absent, review_known=skipped_known)


def choose(metrics):
    """Maximise correct automatic links with zero observed validation errors."""
    return max((k for k in GRID if metrics[k]["wrong"] == 0),
               key=lambda k: (metrics[k]["correct"], -k))
