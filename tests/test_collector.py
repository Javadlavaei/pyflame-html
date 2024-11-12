from pathlib import Path

from pyflame_html.collector import ProfileSummary, profile_callable, profile_script


def _inner(n: int) -> int:
    total = 0
    for i in range(n):
        total += i * i
    return total


def _outer() -> int:
    return _inner(25_000)


def test_profile_callable_captures_stats_and_tree(tmp_path: Path):
    value, summary = profile_callable(_outer, label="outer_run")
    assert value > 0
    assert summary.total_calls > 0
    names = {s.name for s in summary.stats}
    assert "_outer" in names
    assert "_inner" in names
    assert summary.tree.value_ms > 0

    snap = tmp_path / "snap.json"
    summary.save_json(snap)
    loaded = ProfileSummary.load_json(snap)
    assert loaded.target == "outer_run"
    assert len(loaded.stats) == len(summary.stats)


def test_profile_script_executes_file(tmp_path: Path):
    script = tmp_path / "sample.py"
    script.write_text(
        "def work():\n    return sum(i * i for i in range(10000))\n\nwork()\n",
        encoding="utf-8",
    )
    summary = profile_script(script)
    assert summary.target == "sample.py"
    assert any(s.name == "work" for s in summary.stats)
