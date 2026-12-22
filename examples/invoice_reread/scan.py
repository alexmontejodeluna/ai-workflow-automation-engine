"""Render paired amount rows and read their pixels once. No external API."""
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, __version__ as pillow

from lab import documents, euros


def render(doc, path):
    image = Image.new("L", (1190, 318), 255)
    pen = ImageDraw.Draw(image)
    font = ImageFont.truetype("DejaVuSansMono.ttf", 40)
    order = ("offer", "invoice") if doc["offer_first"] else ("invoice", "offer")
    pen.text((40, 20), f"{'DOCUMENTO':<12}{'BASE':>10}{'IVA':>10}{'TOTAL':>10}", 0, font)
    for index, name in enumerate(order):
        label = "OFERTA" if name == "offer" else "FACTURA"
        text = f"{label:<12}" + "".join(f"{euros(x):>10}" for x in doc[name])
        pen.text((40, 120 + index * 90), text, 0, font)
    image.save(path)


def run():
    version = subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0]
    print("ENV", json.dumps({"ocr": version, "pillow": pillow, "language": "eng", "psm": 6}))
    with TemporaryDirectory() as temp:
        for doc in documents():
            path = Path(temp) / (doc["id"] + ".png")
            render(doc, path)
            out = subprocess.run(
                ["tesseract", str(path), "stdout", "-l", "eng", "--psm", "6"],
                text=True, capture_output=True, check=True, timeout=15
            )
            print("READ", json.dumps([doc["id"], out.stdout.splitlines()]))


if __name__ == "__main__":
    run()
