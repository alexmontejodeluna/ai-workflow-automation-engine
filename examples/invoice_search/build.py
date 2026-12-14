"""Build the portable review dashboard from a frozen evaluation report."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def render():
    data = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    template = (HERE / "view.html.in").read_text(encoding="utf-8")
    if template.count("@@REPORT@@") != 1:
        raise ValueError("Check data placeholder")
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",",":"))
    return template.replace("@@REPORT@@", raw.replace("<","\\u003c"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    html = render()
    path = HERE / "index.html"
    if args.check:
        if path.read_text(encoding="utf-8") != html:
            raise SystemExit("Rebuild index.html")
    else:
        path.write_text(html, encoding="utf-8", newline="\n")
