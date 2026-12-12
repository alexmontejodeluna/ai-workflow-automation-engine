"""An isolated synthetic invoice run. Monetary inputs are integers in cents."""
import sys
import json
from pathlib import Path
from functools import lru_cache
from contextlib import closing
from decimal import Decimal
import ollama_client

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))
from ai_router.dataset import build_enterprise_dataset
from ai_router.models import CalibratedTfidfLogistic
from llm_dlp_gateway.detectors import detect_validated
from llm_dlp_gateway.policy import inspect_text
from ent_ai_hub.erp_db import init_erp_database
from ent_ai_hub.sql_guard import GuardedSqlExecutor
from ent_ai_hub.rag_engine import HybridRBACRetriever, InternalDoc, ENTERPRISE_DOCS
from workflow_engine.schemas import IntakeEvent
from workflow_engine.erp_dispatcher import SimulatedErpWebhookServer, IdempotentWorkflowEngine
from workflow_engine.rules_gate import evaluate_business_rules

ORDER = "Three-way match exception on supplier invoice INV-14000 awaiting ledger posting."
UNCLEAR = "Invoice variance. The procurement manager opened the order and finance is checking the ledger. Which team owns the next step?"
# Non-functional test marker for the detector. No credential or actual customer data.
MARKER = "AKIA" + "0" * 16
DOC = InternalDoc("AP-01", "Control previo de facturas", "finance", frozenset({"finance"}),
                  "Supplier invoice ledger posting. Validar proveedor e importes. "
                  "Revisar si el total alcanza 10.000 € o si la confianza de lectura baja del 85 %.")
CASES = {
    "normal": {}, "retry": {"fault": "transient_503"}, "duplicate": {"repeat": True},
    "approval": {"base": 1000000}, "low": {"quality": 71}, "invalid": {"offset": 5000},
    "denied": {"role": "support"}, "block": {"marker": True}, "ambiguous": {"ambiguous": True},
    "permanent": {"fault": "permanent_422"},
}
CUT = .80


@lru_cache(maxsize=1)
def train():
    rows = build_enterprise_dataset(seed=2026)
    model = CalibratedTfidfLogistic(max_features=600)
    model.fit([r for r in rows if r.split == "train"], [r for r in rows if r.split == "calibration"])
    return model


def sample(case, **overrides):
    cfg = dict(base=250000, offset=0, quality=98, role="finance", repeat=False, approve=False,
               fault="none", marker=False, ambiguous=False)
    if case not in CASES or set(overrides) - cfg.keys():
        raise ValueError("Invalid parameters")
    cfg.update(CASES[case])
    cfg.update(overrides)
    for k, low, high in (("base", 100, 10000000), ("quality", 0, 100), ("offset", 0, 5000)):
        if type(cfg[k]) is not int or not low <= cfg[k] <= high:
            raise ValueError(k)
    if cfg["offset"] not in (0, 5000) or cfg["role"] not in ("finance", "support"):
        raise ValueError("Invalid offset or role")
    if cfg["fault"] not in ("none", "transient_503", "permanent_422"):
        raise ValueError("Invalid fault")
    for flag in ("repeat", "approve", "marker", "ambiguous"):
        if type(cfg[flag]) is not bool:
            raise ValueError(flag)
    return cfg


def access(role):
    with closing(init_erp_database()) as db:
        # Fixed query to check the read path. No user / model supplied SQL.
        result = GuardedSqlExecutor(db).execute("SELECT invoice_id FROM invoices LIMIT 1", role)
    hits = HybridRBACRetriever([DOC, *ENTERPRISE_DOCS]).retrieve("Supplier invoice ledger posting", role)
    policy = next((h for h in hits if h.doc_id == DOC.doc_id), None)
    return dict(sql=result.allowed, policy=policy.doc_id if policy else None,
                excerpt=policy.excerpt if policy else None)


def run(case="normal", *, use_ollama=False, **overrides):
    cfg = sample(case, **overrides)
    base = cfg["base"]
    vat = (base * 21 + 50) // 100
    total = base + vat + cfg["offset"]
    out = dict(config=cfg, vat=vat, total=total, postings=0, attempts=0,
               events=[], llm={"status": "off"}, access=None, route=None, gate=None)
    def finish(state):
        return dict(out, state=state)

    text = (UNCLEAR if cfg["ambiguous"] else ORDER) + " Contact: billing@example.test"
    if cfg["marker"]:
        text += " " + MARKER
    check = inspect_text(text, "invoice", detect_validated)
    out.update(privacy=check.decision, safe=check.outgoing_text)
    if not check.outgoing_text or check.decision == "BLOCK":
        return finish("BLOCK")
    auth = access(cfg["role"])
    out["access"] = auth
    if not (auth["sql"] and auth["policy"]):
        return finish("DENIED")
    team, score = train().predict_one(check.outgoing_text)
    out["route"] = dict(team=team, score=round(score, 8))
    if team != "finance_ap" or score < CUT:
        if use_ollama:
            out["llm"] = ollama_client.classify(check.outgoing_text)
        # A generative suggestion never authorizes posting.
        return finish("ROUTE_REVIEW")
    money = lambda n: float(Decimal(n) / 100)
    event = IntakeEvent(event_id="A", source_doc_id="INV-14000", department=team,
                        vendor="Alba Components SL", subtotal_eur=money(base), vat_eur=money(vat),
                        total_eur=money(total), extraction_confidence=cfg["quality"]/100,
                        raw_summary=check.outgoing_text, simulated_erp_fault=cfg["fault"])
    out["gate"] = evaluate_business_rules(event).code
    erp = SimulatedErpWebhookServer()
    engine = IdempotentWorkflowEngine(erp_server=erp, max_retries=3)
    try:
        record = engine.process_event(event)
        out["events"].append(record.state)
        out["attempts"] += record.attempts
        if record.state == "PENDING_HUMAN_APPROVAL" and cfg["approve"]:
            record = engine.approve_human_item(record.workflow_id)
            out["events"].append(record.state)
            out["attempts"] += record.attempts
        if record.state == "COMPLETED" and cfg["repeat"]:
            second = engine.process_event(event.model_copy(update={"event_id": "B"}))
            out["events"].append(second.state)
            out["attempts"] += second.attempts
        out["postings"] = len(erp.postings)
        return finish(record.state)
    finally:
        engine.conn.close()


if __name__ == "__main__":
    for key in CASES:
        out = run(key, use_ollama="--ollama" in sys.argv)
        print(key, out["state"], out["postings"], out["route"], out["llm"])
        if key == "ambiguous" and "--require-ollama" in sys.argv:
            if out["llm"]["status"] != "ok" or not out["llm"].get("tokens"):
                sys.exit("No verified Ollama response")
