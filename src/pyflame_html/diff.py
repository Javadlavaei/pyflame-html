from __future__ import annotations

from dataclasses import dataclass

from pyflame_html.collector import ProfileSummary


@dataclass(frozen=True)
class DiffRow:
    key: str
    before_ms: float
    after_ms: float
    delta_ms: float
    pct_change: float | None


def diff_profiles(
    before: ProfileSummary,
    after: ProfileSummary,
    *,
    min_delta_ms: float = 0.01,
) -> list[DiffRow]:
    left = {s.key: s.cumulative_ms for s in before.stats}
    right = {s.key: s.cumulative_ms for s in after.stats}
    rows: list[DiffRow] = []
    for key in set(left) | set(right):
        b = left.get(key, 0.0)
        a = right.get(key, 0.0)
        delta = a - b
        if abs(delta) < min_delta_ms:
            continue
        pct = ((delta / b) * 100.0) if b > 0 else None
        rows.append(DiffRow(key=key, before_ms=b, after_ms=a, delta_ms=delta, pct_change=pct))
    rows.sort(key=lambda r: abs(r.delta_ms), reverse=True)
    return rows


def render_diff_table(rows: list[DiffRow], *, top: int = 20) -> str:
    if not rows:
        return "No significant timing differences."
    lines = [
        f"{'BEFORE (ms)':>11s}  {'AFTER (ms)':>10s}  {'DELTA (ms)':>10s}  {'CHANGE':>8s}  FUNCTION",
        "-" * 80,
    ]
    for r in rows[:top]:
        pct = f"{r.pct_change:+.1f}%" if r.pct_change is not None else "new"
        lines.append(
            f"{r.before_ms:>11.2f}  {r.after_ms:>10.2f}  {r.delta_ms:>+10.2f}  {pct:>8s}  {r.key}"
        )
    return "\n".join(lines)
