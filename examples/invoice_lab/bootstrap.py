"""Fetch only the four projects' pinned, MIT-licensed source files."""
from pathlib import Path
import hashlib
import json
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def blob_id(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def prepare():
    for item in json.loads((ROOT / "sources.json").read_text()):
        folder = ROOT / "vendor" / item["module"]
        folder.mkdir(parents=True, exist_ok=True)
        for path, digest in item["files"].items():
            dest = folder / Path(path).name
            if dest.exists() and blob_id(dest.read_bytes()) == digest:
                continue
            url = f"https://raw.githubusercontent.com/alexmontejodeluna/{item['repo']}/{item['commit']}/{path}"
            with urlopen(url, timeout=30) as response:
                data = response.read(500000)
            if blob_id(data) != digest:
                raise ValueError(f"Unexpected source blob for {path}")
            dest.write_bytes(data)
        print(item["module"], item["commit"][:10], "OK")


if __name__ == "__main__":
    prepare()
