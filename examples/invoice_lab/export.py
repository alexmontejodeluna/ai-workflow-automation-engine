"""Build the portable browser model and deterministic reference cases."""
import json
from pathlib import Path
import pipeline as p

def export():
    model = p.train()
    data = dict(cases={case: p.run(case) for case in p.CASES}, cutoff=p.CUT,
                classes=model.classes, vocab=model.vocab, idf=model.idf.tolist(),
                W=model.W.tolist(), b=model.b.tolist(), temperature=float(model.temperature))
    web = Path(__file__).parent / "web"
    web.mkdir(exist_ok=True)
    (web / "model.js").write_text("const LAB=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n",
                                  encoding="utf-8")


if __name__ == "__main__":
    export()
