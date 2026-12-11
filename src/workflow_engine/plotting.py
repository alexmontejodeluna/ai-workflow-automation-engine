"""4-panel executive Matplotlib dashboard for Enterprise AI Workflow Automation Engine."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from workflow_engine.schemas import BenchmarkReport

_LABELS = {
    "naive_direct_webhook": "Naive Direct\nWebhook",
    "rules_only_no_idempotency": "Rules Only\n(No Idempotency)",
    "resilient_idempotent_engine": "Resilient Engine\n(Rules+Idem+DLQ)",
}
_COLORS = ["#DC2626", "#F59E0B", "#059669"]


def render_workflow_dashboard(report: BenchmarkReport, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#334155",
            "axes.linewidth": 0.9,
            "grid.color": "#CBD5E1",
            "grid.linestyle": "--",
            "grid.alpha": 0.6,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.8), dpi=160)
    fig.patch.set_facecolor("#F8FAFC")

    naive = next(a for a in report.architectures if a.architecture == "naive_direct_webhook")
    res = next(a for a in report.architectures if a.architecture == "resilient_idempotent_engine")

    fig.suptitle(
        "Enterprise AI Workflow Automation Engine: Idempotency, Business Rules, Retries, DLQ & HITL",
        fontsize=14.4,
        fontweight="bold",
        color="#0F172A",
        y=0.976,
    )
    fig.text(
        0.5,
        0.938,
        (
            f"{report.total_events}-Event Operations Stream  |  "
            f"Bad + Duplicate ERP Postings: Naive {naive.duplicate_erp_postings + naive.invalid_or_unapproved_postings} → Engine 0  |  "
            f"Transient Recovery: {res.transient_recovery_pct:.0f}%  |  DLQ Capture: {res.dlq_capture_pct:.0f}%  |  "
            f"Batch Rework Cost: €{naive.estimated_rework_cost_eur:,.0f} → €0"
        ),
        ha="center",
        fontsize=9.6,
        fontweight="bold",
        color="#334155",
    )

    x = np.arange(len(report.architectures))
    x_names = [_LABELS[a.architecture] for a in report.architectures]

    # Panel 1: Duplicate & Invalid/Unapproved ERP Postings
    ax1 = axes[0, 0]
    ax1.set_facecolor("#FFFFFF")
    dups = [a.duplicate_erp_postings for a in report.architectures]
    invs = [a.invalid_or_unapproved_postings for a in report.architectures]
    w = 0.34
    b1 = ax1.bar(x - w / 2, dups, w, color="#F59E0B", edgecolor="#1E293B", linewidth=0.6, label="Duplicate ERP Postings")
    b2 = ax1.bar(x + w / 2, invs, w, color="#DC2626", edgecolor="#1E293B", linewidth=0.6, label="Invalid / Unapproved Postings")
    for bars in (b1, b2):
        for bar in bars:
            val = int(bar.get_height())
            ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.6, f"{val}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(x_names, fontsize=8.6, fontweight="bold")
    ax1.set_ylim(0, max(dups + invs) + 6)
    ax1.set_ylabel("Corrupted ERP Postings (Lower is Better)", fontsize=9.2, color="#334155")
    ax1.set_title("1. Duplicate & Invalid ERP Postings Prevented", fontsize=11.2, fontweight="bold", color="#0F172A", pad=8)
    ax1.grid(True, axis="y")
    ax1.legend(loc="upper right", fontsize=8.1)

    # Panel 2: Transient 503 Recovery, DLQ Capture & Valid STP Completion (%)
    ax2 = axes[0, 1]
    ax2.set_facecolor("#FFFFFF")
    rec_vals = [a.transient_recovery_pct for a in report.architectures]
    dlq_vals = [a.dlq_capture_pct for a in report.architectures]
    stp_vals = [a.valid_stp_completion_pct for a in report.architectures]
    w2 = 0.25
    b_stp = ax2.bar(x - w2, stp_vals, w2, color="#0284C7", edgecolor="#1E293B", linewidth=0.6, label="Valid STP Completion (%)")
    b_rec = ax2.bar(x, rec_vals, w2, color="#059669", edgecolor="#1E293B", linewidth=0.6, label="Transient 503 Recovery (%)")
    b_dlq = ax2.bar(x + w2, dlq_vals, w2, color="#6366F1", edgecolor="#1E293B", linewidth=0.6, label="Permanent Error DLQ Capture (%)")
    for bars in (b_stp, b_rec, b_dlq):
        for bar in bars:
            v = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, v + 1.8, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(x_names, fontsize=8.6, fontweight="bold")
    ax2.set_ylim(0, 126)
    ax2.set_ylabel("Rate (%)", fontsize=9.2, color="#334155")
    ax2.set_title("2. Valid STP Completion, Retry Recovery & DLQ Isolation", fontsize=11.2, fontweight="bold", color="#0F172A", pad=8)
    ax2.grid(True, axis="y")
    ax2.legend(loc="upper left", fontsize=7.9)

    # Panel 3: Operational Outcome Breakdown in Resilient Engine
    ax3 = axes[1, 0]
    ax3.set_facecolor("#FFFFFF")
    breakdown = [
        ("Completed STP (1st Try)", res.auto_completed_stp - res.recovered_on_retry, "#0284C7"),
        ("Recovered on Bounded Retry", res.recovered_on_retry, "#059669"),
        ("Duplicates Skipped (Ledger)", res.duplicates_skipped, "#10B981"),
        ("HITL Approval Queue (≥€10k / Low Conf)", res.hitl_queued, "#F59E0B"),
        ("DLQ Isolated (Rules Violations)", res.dlq_queued, "#6366F1"),
    ]
    y3 = np.arange(len(breakdown))[::-1]
    b3 = ax3.barh(y3, [b[1] for b in breakdown], color=[b[2] for b in breakdown], height=0.56, edgecolor="#1E293B", linewidth=0.6)
    for bar, b in zip(b3, breakdown):
        ax3.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2, f"{b[1]} events", va="center", ha="left", fontsize=8.7, fontweight="bold")
    ax3.set_yticks(y3)
    ax3.set_yticklabels([b[0] for b in breakdown], fontsize=8.2, fontweight="bold")
    ax3.set_xlim(0, 112)
    ax3.set_xlabel("Events Handled Cleanly (Total = 150)", fontsize=9.2, color="#334155")
    ax3.set_title("3. Deterministic Event Routing Inside Resilient Engine", fontsize=11.2, fontweight="bold", color="#0F172A", pad=8)
    ax3.grid(True, axis="x")

    # Panel 4: Operational Rework Cost per 150-Event Batch (€)
    ax4 = axes[1, 1]
    ax4.set_facecolor("#FFFFFF")
    costs = [a.estimated_rework_cost_eur for a in report.architectures]
    b4 = ax4.bar(x, costs, width=0.50, color=_COLORS, edgecolor="#1E293B", linewidth=0.7)
    for bar, c in zip(b4, costs):
        ax4.text(bar.get_x() + bar.get_width() / 2, c + max(costs) * 0.025, f"€{c:,.0f}", ha="center", va="bottom", fontsize=9.6, fontweight="bold")
    ax4.set_xticks(x)
    ax4.set_xticklabels(x_names, fontsize=8.6, fontweight="bold")
    ax4.set_ylim(0, max(costs) * 1.18)
    ax4.set_ylabel("Batch Rework Cost (€ — €45/bad ERP post, €18/drop)", fontsize=9.0, color="#334155")
    ax4.set_title("4. Operational Rework Cost per 150-Event Batch (€)", fontsize=11.2, fontweight="bold", color="#0F172A", pad=8)
    ax4.grid(True, axis="y")

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.92])
    fig.savefig(out_path, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_path
