"""CLI entrypoint for Enterprise AI Workflow Automation Engine."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from workflow_engine.benchmark import run_benchmark
from workflow_engine.plotting import render_workflow_dashboard


def cmd_benchmark(out_dir: Path, chart: Path, seed: int) -> int:
    report = run_benchmark(seed=seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")

    with (out_dir / "workflow_comparison.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "architecture",
                "auto_completed_stp",
                "recovered_on_retry",
                "duplicates_skipped",
                "duplicate_erp_postings",
                "invalid_or_unapproved_postings",
                "transient_recovery_pct",
                "dlq_capture_pct",
                "hitl_intercept_pct",
                "valid_stp_completion_pct",
                "estimated_rework_cost_eur",
            ]
        )
        for a in report.architectures:
            w.writerow(
                [
                    a.architecture,
                    a.auto_completed_stp,
                    a.recovered_on_retry,
                    a.duplicates_skipped,
                    a.duplicate_erp_postings,
                    a.invalid_or_unapproved_postings,
                    a.transient_recovery_pct,
                    a.dlq_capture_pct,
                    a.hitl_intercept_pct,
                    a.valid_stp_completion_pct,
                    a.estimated_rework_cost_eur,
                ]
            )

    render_workflow_dashboard(report, chart)

    print(f"AI Workflow Automation Benchmark | {report.total_events} events | seed={seed}")
    for a in report.architectures:
        print(
            f"  {a.architecture:<28} STP={a.valid_stp_completion_pct:5.1f}% | "
            f"DupPost={a.duplicate_erp_postings:2d} | BadPost={a.invalid_or_unapproved_postings:2d} | "
            f"RetryRec={a.transient_recovery_pct:5.1f}% | DLQ={a.dlq_capture_pct:5.1f}% | "
            f"HITL={a.hitl_intercept_pct:5.1f}% | Rework=€{a.estimated_rework_cost_eur:,.0f}"
        )
    print(f"Artifacts written to {out_dir} and {chart}")
    return 0


def cmd_serve(host: str, port: int) -> int:
    import uvicorn

    from workflow_engine.api import create_app

    uvicorn.run(create_app(), host=host, port=port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enterprise AI Workflow Automation Engine")
    sub = parser.add_subparsers(dest="cmd")

    b = sub.add_parser("benchmark", help="Run the 150-event automation benchmark (default).")
    b.add_argument("--out-dir", type=Path, default=Path("outputs"))
    b.add_argument("--chart", type=Path, default=Path("assets/workflow_engine_overview.png"))
    b.add_argument("--seed", type=int, default=2026)

    s = sub.add_parser("serve", help="Serve FastAPI workflow automation engine.")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8092)

    args = parser.parse_args(argv)
    if args.cmd == "serve":
        return cmd_serve(args.host, args.port)
    if args.cmd is None:
        return cmd_benchmark(Path("outputs"), Path("assets/workflow_engine_overview.png"), 2026)
    return cmd_benchmark(args.out_dir, args.chart, args.seed)


if __name__ == "__main__":
    raise SystemExit(main())
