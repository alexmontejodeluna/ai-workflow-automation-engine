"""Compare the browser runner against the actual Python pipeline. Requires Node."""
import itertools, json, subprocess
from pathlib import Path
import pipeline as p

web = Path(__file__).parent / "web"
js = (web / "model.js").read_text(encoding="utf-8") + (web / "app.js").read_text(encoding="utf-8")
items = [p.run(key) for key in p.CASES]
for base, quality, fault, role, repeat, approve in itertools.product(
        [250000, 826445, 826446], [84, 85], ["none", "transient_503", "permanent_422"],
        ["finance", "support"], [True, False], [True, False]):
    items.append(p.run(base=base, quality=quality, fault=fault, role=role, repeat=repeat, approve=approve))
configs = json.dumps([x["config"] for x in items])
js += "\nconsole.log(JSON.stringify(" + configs + ".map(evaluate)))"
browser = json.loads(subprocess.check_output(["node", "-"], input=js.encode()))
assert len(items) == len(browser)
for source, target in zip(items, browser):
    for key in source:
        if key == "llm":  # Live local vs. explicitly labelled recorded output
            continue
        if key == "route" and source[key]:
            assert source[key]["team"] == target[key]["team"]
            assert abs(source[key]["score"] - target[key]["score"]) < 1e-6
        else:
            assert source[key] == target[key], (key, source, target)
print(f"Verified {len(items)} Python/browser comparisons, excluding the offline LLM note.")
