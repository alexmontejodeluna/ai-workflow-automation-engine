"""Produce a versioned OCR transcript from raster pixels alone."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess

from PIL import ImageFilter
import pypdfium2 as pdfium

from documents import batch, pdf_bytes

PROFILES = {"clear": (160, 0), "blur": (72, 0.85)}


def pixels(row, mode):
    # The scan represents the second arrival. XML is used to reconstruct that
    # page in the generator. Tesseract only receives a grayscale PNG on stdin.
    dpi, radius = PROFILES[mode]
    pdf = pdf_bytes(row["xml"], row["order"], (int(row["id"])-1) % 4)
    with pdfium.PdfDocument(pdf) as doc:
        page = doc[0]
        img = page.render(scale=dpi/72, grayscale=True).to_pil().copy()
    if radius:
        img = img.filter(ImageFilter.GaussianBlur(radius))
    stream = BytesIO()
    img.save(stream, format="PNG")
    return stream.getvalue()


def run():
    version = subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0]
    print("OCR_VERSION", version, flush=True)
    for row in batch():
        for mode, (dpi, _) in PROFILES.items():
            png = pixels(row, mode)
            result = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", "eng+spa", "--dpi", str(dpi), "--psm", "6"],
                env={**os.environ, "OMP_THREAD_LIMIT": "1"}, check=True,
                input=png, capture_output=True, timeout=25)
            output = dict(id=row["id"], mode=mode, sha256=sha256(png).hexdigest(),
                          text=result.stdout.decode("utf-8").strip())
            print("OCR_ROW", json.dumps(output, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--sample", choices=PROFILES)
    cli.add_argument("--case", default="31")
    args = cli.parse_args()
    if args.sample:
        row = next(r for r in batch() if r["id"] == args.case)
        filename = f"sample-{row['id']}-{args.sample}.png"
        Path(filename).write_bytes(pixels(row, args.sample))
        print(filename)
    else:
        run()
