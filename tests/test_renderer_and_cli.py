from pathlib import Path

from pyflame_html.cli import main
from pyflame_html.collector import FlameNode, FuncStat, ProfileSummary
from pyflame_html.diff import diff_profiles, render_diff_table
from pyflame_html.renderer import render_flamegraph_html, render_text_table


def _sample_summary(target: str, ms: float) -> ProfileSummary:
    stat = FuncStat(
        filename="/app/work.py",
        lineno=10,
        name="compute",
        calls=100,
        primitive_calls=100,
        total_ms=ms * 0.7,
        cumulative_ms=ms,
    )
    tree = FlameNode(
        name=target,
        filename="",
        lineno=0,
        value_ms=ms,
        children=[FlameNode(name="compute", filename="work.py", lineno=10, value_ms=ms)],
    )
    return ProfileSummary(target=target, total_ms=ms, total_calls=100, stats=[stat], tree=tree)


def test_html_flamegraph_is_self_contained_and_escaped():
    summary = _sample_summary("demo<script>", 42.5)
    html_out = render_flamegraph_html(summary)
    assert "<!doctype html>" in html_out
    assert "<svg id=\"chart\">" in html_out
    assert "demo&lt;script&gt;" in html_out
    assert "<script src=" not in html_out and "<link " not in html_out
    assert "compute" in render_text_table(summary, top=5)


def test_diff_detects_regression():
    before = _sample_summary("run", 10.0)
    after = _sample_summary("run", 25.0)
    rows = diff_profiles(before, after)
    assert len(rows) == 1
    assert rows[0].delta_ms == 15.0
    table = render_diff_table(rows)
    assert "+15.00" in table
    assert "+150.0%" in table


def test_cli_run_render_and_diff(tmp_path: Path, capsys):
    script = tmp_path / "job.py"
    script.write_text("sum(range(5000))\n", encoding="utf-8")
    snap = tmp_path / "snap.json"
    out_html = tmp_path / "out.html"

    assert main(["run", str(script), "-o", str(out_html), "--json", str(snap)]) == 0
    assert out_html.is_file() and snap.is_file()
    assert main(["render", str(snap), "-o", str(tmp_path / "re.html")]) == 0
    assert main(["diff", str(snap), str(snap)]) == 0
    assert "No significant" in capsys.readouterr().out
    assert main(["run", str(tmp_path / "missing.py")]) == 2
