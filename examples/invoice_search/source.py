"""Convert the UCI Online Retail workbook to an invoice index, without customer IDs."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile

from search import Document

URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"


def aggregate(rows):
    # Reject the entire invoice on a malformed line. A zero-price line is allowed.
    bad = set()
    days = {}
    totals = defaultdict(Decimal)
    lines = 0
    for number, quantity, when, price in rows:
        lines += 1
        key = str(number).strip()
        if not re.fullmatch(r"[0-9]{6}", key):
            continue
        if (type(quantity) is not int or quantity <= 0 or not isinstance(when, datetime)
                or type(price) not in (int, float) or price < 0):
            bad.add(key)
            continue
        day = when.date().toordinal()
        if days.setdefault(key, day) != day:
            bad.add(key)
        totals[key] += Decimal(str(price)) * quantity
    docs = []
    for key, amount in sorted(totals.items()):
        pence = int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if key not in bad and pence > 0:
            docs.append(Document(key, days[key], pence))
    return docs, lines


def load(path):
    from openpyxl import load_workbook
    digest = sha256(Path(path).read_bytes()).hexdigest()
    with ZipFile(path) as outer:
        info = outer.getinfo("Online Retail.xlsx")
        if info.file_size > 40_000_000:
            raise ValueError("Unexpected workbook size")
        from io import BytesIO
        workbook = load_workbook(BytesIO(outer.read(info)), read_only=True, data_only=True)
        try:
            rows = workbook.worksheets[0].iter_rows(max_col=6, values_only=True)
            a, _, _, q, d, p = next(rows)
            if (a,q,d,p) != ("InvoiceNo","Quantity","InvoiceDate","UnitPrice"):
                raise ValueError("Unexpected columns")
            docs, n = aggregate((a,q,d,p) for a,_,_,q,d,p in rows)
        finally:
            workbook.close()
    if n != 541909 or len(docs) < 10000:
        raise ValueError(f"Check workbook: {n} lines, {len(docs)} valid invoices")
    return docs, {"source": URL, "sha256": digest, "lines": n, "invoices": len(docs)}
