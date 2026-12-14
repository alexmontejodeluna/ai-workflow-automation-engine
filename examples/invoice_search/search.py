"""Read-only retrieval. Ranking is never permission to merge or post."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from math import log
import re


@dataclass(frozen=True)
class Document:
    number: str
    day: int
    pence: int

    def __post_init__(self):
        if self.number != "" and not re.fullmatch(r"[0-9]{6}", self.number):
            raise ValueError("Expected six digits or a missing number")
        if type(self.day) != int or type(self.pence) != int or self.pence <= 0:
            raise ValueError("Invalid date or amount")
        date.fromordinal(self.day)


def masks(number):
    # Include the position so that deletion at different offsets cannot match.
    for i in range(len(number)):
        yield number[:i] + "*" + number[i+1:]


def evidence(q, other):
    if not q.number:
        n = "missing"
    elif q.number == other.number:
        n = "same"
    elif sum(a != b for a,b in zip(q.number, other.number)) == 1:
        n = "near"
    else:
        n = "other"
    return n, q.day == other.day, q.pence == other.pence


class Index:
    """One merchant. For multiple merchants, create an independent index per scope."""
    def __init__(self, docs):
        self.by_id = {}
        self.amounts = defaultdict(set)
        self.patterns = defaultdict(set)
        for doc in docs:
            if not doc.number or doc.number in self.by_id:
                raise ValueError("Archive numbers must be present and unique")
            self.by_id[doc.number] = doc
            self.amounts[doc.pence].add(doc.number)
            for mask in masks(doc.number):
                self.patterns[mask].add(doc.number)

    def candidates(self, q):
        ids = set(self.amounts.get(q.pence, ()))
        for key in masks(q.number):
            ids.update(self.patterns.get(key, ()))
        return [(n, evidence(q, self.by_id[n])) for n in sorted(ids)]


def rules(features):
    number, day, amount = features
    return {"same": 3, "near": 1, "other": 0, "missing": 0}[number] + 2*day + 2*amount


def supported(features):
    number, day, amount = features
    return int(number in ("near", "same")) + day + amount >= 2


class Ranker:
    """Categorical naive Bayes log likelihood ratio. No probability threshold."""
    def __init__(self):
        self.counts = [[Counter() for _ in range(3)] for _ in range(2)]
        self.totals = [0, 0]
        self.cache = {}

    def observe(self, features, match):
        y = int(match)
        self.totals[y] += 1
        for counter, value in zip(self.counts[y], features):
            counter[value] += 1
        self.cache.clear()

    def score(self, features):
        if min(self.totals) == 0:
            raise ValueError("Training requires both classes")
        if features not in self.cache:
            s = 0.0
            for i, (v, size) in enumerate(zip(features, (4,2,2))):
                for y, sign in ((1,1), (0,-1)):
                    s += sign * log((self.counts[y][i][v]+1) / (self.totals[y]+size))
            self.cache[features] = round(s, 9)
        return self.cache[features]


def rank(q, candidates, model):
    # Input sorted by document number. Fix tie order here for every caller.
    fixed = sorted(candidates)
    learned = sorted(fixed, key=lambda x: -model.score(x[1]))
    return {
        "id": [n for n, _ in fixed if n == q.number],
        "rules": [n for n, _ in sorted(fixed, key=lambda x: -rules(x[1]))],
        "model": [n for n, _ in learned],
        "gate": [n for n, f in learned if supported(f)],
        # Exploratory variant added after the initial benchmark. Rank stays fixed.
        "strict": [n for n, f in learned if f[1] and f[2]],
    }


def seed(number, salt):
    return int(sha256((salt + ":" + number).encode("ascii")).hexdigest()[:16], 16)


def typo(number):
    value = seed(number, "digit")
    i = 3 + value % 3
    d = (int(number[i]) + 1 + (value // 3) % 9) % 10
    return number[:i] + str(d) + number[i+1:]


def probes(doc):
    damaged = typo(doc.number)
    yield "clean", doc
    yield "digit", Document(damaged, doc.day, doc.pence)
    yield "missing", Document("", doc.day, doc.pence)
    yield "double", Document(damaged, doc.day, doc.pence + 100)


def split(docs):
    cutoff = date(2011,7,1).toordinal()
    early, archive, novel = [], [], []
    for doc in sorted(docs, key=lambda x: x.number):
        if doc.day < cutoff:
            early.append(doc)
        elif seed(doc.number, "holdout") % 5 == 0:
            novel.append(doc)
        else:
            archive.append(doc)
    return early, archive, novel
