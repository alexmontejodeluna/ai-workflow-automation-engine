"""Self-contained synthetic fixtures. Only the generated formats are in scope."""
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from pypdf import PdfReader
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
HEADINGS = ("Factura", "Invoice", "Referencia de facturación", "Billing document ID")
ORDER = ("Pedido", "Order", "Orden de compra", "Purchase order")
NUMBER = re.compile(r"[0-9]{1,12}")


@dataclass(frozen=True)
class Bill:
    buyer: str
    supplier: str
    series: str
    number: str
    issued: str
    net: int
    tax: int
    total: int

    def valid(self):
        try:
            when = date.fromisoformat(self.issued)
        except (ValueError, TypeError):
            return False
        return (when.isoformat() == self.issued
                and all(re.fullmatch(r"[A-Z0-9-]+", x) for x in
                        (self.buyer, self.supplier, self.series))
                and bool(NUMBER.fullmatch(self.number))
                and all(type(a) is int and a >= 0 for a in (self.net, self.tax, self.total))
                and 0 < self.total < 2**63 and self.net + self.tax == self.total)

    @property
    def key(self):
        return self.buyer, self.supplier, int(self.issued[:4]), self.series, self.number


def fixture(i):
    """The evaluation labels never enter either parser or the model request."""
    if not 1 <= i <= 48:
        raise ValueError("Invalid fixture")
    net = 10000 + (i % 7) * 1000
    base = Bill("ORG-1", f"SUP-{i%5+1}", "F", f"{i:05d}",
                f"2026-03-{1+(i-1)%28:02d}", net, net * 21 // 100, net * 121 // 100)
    if i <= 24:
        return base, base, "copy", "one"
    if i <= 28:
        return base, replace(base, net=net+1000, tax=base.tax+210, total=base.total+1210), "total", "review"
    if i <= 32:
        return base, replace(base, net=net+100, tax=base.tax-100), "split", "review"
    if i <= 36:
        return base, replace(base, supplier="SUP-9"), "supplier", "two"
    if i <= 40:
        return base, replace(base, number=str(i)), "zeros", "two"
    return base, replace(base, number=""), "missing", "review"


def money(cents, mark="."):
    return f"{cents // 100}{mark}{cents % 100:02d}"


def cents(text):
    if not re.fullmatch(r"[0-9]{1,14}[.,][0-9]{2}", text):
        raise ValueError("Expected a simple amount with two decimals")
    return int(Decimal(text.replace(",", ".")) * 100)


def pdf_bytes(bill, order, layout):
    data = BytesIO()
    doc = canvas.Canvas(data, pagesize=(460, 504), invariant=1, pageCompression=0)
    doc.setTitle("Synthetic invoice / Factura de prueba")
    doc.setAuthor("Invoice format lab")
    lines = [f"{HEADINGS[layout]}: {bill.number or '-'}", f"{ORDER[layout]}: {order}"]
    if layout >= 2:
        lines.reverse()
    lines.extend(["Buyer: " + bill.buyer, "Supplier: " + bill.supplier, "Series: " + bill.series,
                  "Date: " + bill.issued])
    mark = "," if layout % 2 == 0 else "."
    lines += [key + " EUR: " + money(v, mark)
              for key, v in zip(("Net", "Tax", "Total"), (bill.net, bill.tax, bill.total))]
    doc.setFillColorRGB(.05, .18, .27)
    doc.rect(0, 434, 460, 70, fill=1, stroke=0)
    doc.setFillColorRGB(1, 1, 1)
    doc.setFont("Helvetica-Bold", 14)
    doc.drawString(32, 462, "DEMO   /   DATOS SINTETICOS   /   SIN VALOR FISCAL")
    for n, line in enumerate(lines):
        doc.setFillColorRGB(*((.03, .32, .34) if n < 2 else (.07, .16, .24)))
        doc.setFont("Helvetica-Bold" if n in (0, 1, 8) else "Helvetica", 16)
        doc.drawString(32, 394 - 41 * n, line)
    doc.showPage()
    doc.save()
    return data.getvalue()


def xml_bytes(bill):
    root = ET.Element("SyntheticInvoice", currency="EUR")
    for name, value in vars(bill).items():
        ET.SubElement(root, name).text = money(value) if type(value) is int else value
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def parse_xml(raw):
    """Read the fixed, generated XML schema. Not an e-invoicing standard."""
    root = ET.fromstring(raw)
    if (root.tag != "SyntheticInvoice" or root.attrib != {"currency": "EUR"}
            or [e.tag for e in root] != list(Bill.__annotations__)
            or any(len(e) or e.attrib or (not e.text and e.tag != "number") for e in root)):
        raise ValueError("Unexpected XML fixture")
    fields = {e.tag: e.text or "" for e in root}
    for key in ("net", "tax", "total"):
        fields[key] = cents(fields[key])
    return Bill(**fields)


def parse_pdf(raw):
    pages = PdfReader(BytesIO(raw)).pages
    if len(pages) != 1:
        raise ValueError("Expected one generated page")
    lines = pages[0].extract_text().splitlines()
    if len(lines) != 10 or not lines[0].startswith("DEMO"):
        raise ValueError("Unexpected PDF fixture")
    labels = ["Buyer", "Supplier", "Series", "Date", "Net EUR", "Tax EUR", "Total EUR"]
    parts = [line.split(": ", 1) for line in lines[3:]]
    if [pair[0] for pair in parts] != labels or any(len(pair) != 2 for pair in parts):
        raise ValueError("Unexpected PDF fields")
    buyer, supplier, series, issued, net, tax, total = [p[1] for p in parts]
    return Bill(buyer, supplier, series, "", issued, cents(net), cents(tax), cents(total)), lines[1:3]


def batch():
    for i in range(1, 49):
        left, right, case, expected = fixture(i)
        order = f"{80000+i:05d}"
        raw_pdf = pdf_bytes(left, order, (i-1) % 4)
        raw_xml = xml_bytes(right)
        partial, header = parse_pdf(raw_pdf)
        num, = [l.split(": ", 1)[1] for l in header if l.split(": ", 1)[0] in HEADINGS]
        yield dict(id=f"{i:02d}", case=case, expected=expected, order=order,
                   pdf=replace(partial, number=num), header=header, xml=parse_xml(raw_xml),
                   hashes=[sha256(raw).hexdigest() for raw in (raw_pdf, raw_xml)])
