"""Post-hoc sensitivity analysis, kept separate from the original protocol."""
from linkage import GRID, MIN_GAP, propose, measure


def frozen(leaders, cutoff):
    """Raise the cutoff without letting a declined collision back into the batch."""
    if cutoff not in GRID:
        raise ValueError("Invalid cutoff")
    initial = propose(leaders, GRID[0])
    return {key: ref if leaders[key].score >= cutoff and cutoff != 1000 else None
            for key, ref in initial.items()}


def audit(leaders, truth, erp):
    stats = {}
    previous = set(leaders)
    for k in GRID:
        out = frozen(leaders, k)
        accepted = {s for s, ref in out.items() if ref is not None}
        if not accepted <= previous:
            raise RuntimeError("New links appeared under stricter filtering")
        previous = accepted
        stats[str(k)] = measure(out, truth, erp)

    # Count the actual change of decisions when going from 0 to 2 on the same batch.
    before, after = [propose(leaders, k) for k in (0, 2)]
    gained = {s for s in leaders if before[s] is None and after[s] is not None}
    lost = {s for s in leaders if before[s] is not None and after[s] is None}
    wrong = [s for s in gained if truth[s] != after[s]]
    traces = []
    for s in wrong:
        target = after[s]
        scores = [round(r.score, 3) for t, r in leaders.items()
                  if s != t and r.best == target and r.score >= 0 and r.gap >= MIN_GAP]
        if not scores or max(scores) >= 2:
            raise RuntimeError("Unexpected transition")
        traces.append(dict(accepted_score=round(leaders[s].score, 3),
                           filtered_scores=sorted(scores), has_match=truth[s] in erp))
    # Set iteration order varies with the process hash seed. Keep the report stable.
    traces.sort(key=lambda t: (t["accepted_score"], t["filtered_scores"], t["has_match"]),
                reverse=True)
    return dict(frozen=stats, change=dict(gained=len(gained), lost=len(lost),
                new_errors=len(wrong), removed_errors=sum(before[s] != truth[s] for s in lost),
                trace=traces))
