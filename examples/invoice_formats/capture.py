"""Convert the output of scan.py to a replayable record."""
import argparse
import json
import re
from pathlib import Path


def capture(lines, commit, run):
    readings = {}
    version = None
    for line in lines:
        if "OCR_VERSION " in line:
            version = line.split("OCR_VERSION ", 1)[1].strip()
        if "OCR_ROW " in line:
            row = json.loads(line.split("OCR_ROW ", 1)[1])
            key = row.pop("id") + "/" + row.pop("mode")
            if key in readings or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"]):
                raise ValueError(f"Bad transcript at {key}")
            readings[key] = row
    if not version or set(readings) != {f"{i:02d}/{m}" for i in range(1,49)
                                       for m in ("clear", "blur")}:
        raise ValueError("Incomplete transcript")
    return dict(engine=version, commit=commit, run=run, readings=readings)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("log", type=Path)
    cli.add_argument("--commit", default="local")
    cli.add_argument("--run", default="local")
    args = cli.parse_args()
    data = capture(args.log.read_text(encoding="utf-8").splitlines(), args.commit, args.run)
    print(json.dumps(data, ensure_ascii=False, indent=2))
