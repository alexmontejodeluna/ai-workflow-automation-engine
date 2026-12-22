"""Confirm that every rendered decision matches the actual Python implementation."""
import json
from pathlib import Path
from lab import report

root = Path(__file__).parent
record = json.loads((root / "record.json").read_text(encoding="utf-8"))
html = (root / "index.html").read_text(encoding="utf-8")
saved = json.loads(html.split('<script type="application/json" id="data">')[1].split('</script>')[0])
fresh = report(record)
assert saved == fresh, "The viewer no longer matches the original engine. Inspect before release."
assert fresh["summary"]["changes"] == 11
assert fresh["summary"]["missing"] == 2
assert sum(r["decision"] == "review_change" and "DUPLICATE_SKIPPED" in r["replay"]["states"] for r in fresh["rows"]) == 6
for mode in ("replay", "early", "late", "label"):
    counts = fresh["summary"][mode]
    assert counts["wrong"] + counts["clean"] + counts["held"] == 36
    assert counts["entries"] == 36 - counts["held"] + counts["extra"]
print("VERIFIED 36 OCR records and 144 ERP scenarios")
