from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pyflame_html import __version__
from pyflame_html.collector import ProfileSummary, profile_module, profile_script
from pyflame_html.diff import diff_profiles, render_diff_table
from pyflame_html.renderer import render_flamegraph_html, render_text_table


def _emit(summary: ProfileSummary, args: argparse.Namespace) -> int:
    if args.json:
        summary.save_json(args.json)
    if args.output:
        Path(args.output).write_text(render_flamegraph_html(summary), encoding="utf-8")
        print(f"Wrote flamegraph to {args.output}")
    print(render_text_table(summary, top=args.top, sort_by=args.sort))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        summary = profile_script(args.script, args.script_args)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return _emit(summary, args)


def _cmd_module(args: argparse.Namespace) -> int:
    summary = profile_module(args.module, args.module_args)
    return _emit(summary, args)


def _cmd_render(args: argparse.Namespace) -> int:
    path = Path(args.snapshot)
    if not path.is_file():
        print(f"error: snapshot not found: {path}", file=sys.stderr)
        return 2
    summary = ProfileSummary.load_json(path)
    Path(args.output).write_text(render_flamegraph_html(summary), encoding="utf-8")
    print(f"Wrote flamegraph to {args.output}")
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    left_p = Path(args.before)
    right_p = Path(args.after)
    for p in (left_p, right_p):
        if not p.is_file():
            print(f"error: snapshot not found: {p}", file=sys.stderr)
            return 2
    rows = diff_profiles(
        ProfileSummary.load_json(left_p),
        ProfileSummary.load_json(right_p),
        min_delta_ms=args.min_delta,
    )
    print(render_diff_table(rows, top=args.top))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pyflame-html",
        description="Profile Python code and render interactive HTML flamegraphs.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="profile a Python script")
    run.add_argument("script")
    run.add_argument("-o", "--output", default="profile.html")
    run.add_argument("--json", help="write raw snapshot JSON")
    run.add_argument("--top", type=int, default=15)
    run.add_argument("--sort", choices=["cum", "self"], default="cum")
    run.set_defaults(func=_cmd_run)

    mod = sub.add_parser("module", help="profile a runnable Python module")
    mod.add_argument("module")
    mod.add_argument("-o", "--output", default="profile.html")
    mod.add_argument("--json", help="write raw snapshot JSON")
    mod.add_argument("--top", type=int, default=15)
    mod.add_argument("--sort", choices=["cum", "self"], default="cum")
    mod.set_defaults(func=_cmd_module)

    ren = sub.add_parser("render", help="render HTML flamegraph from a JSON snapshot")
    ren.add_argument("snapshot")
    ren.add_argument("-o", "--output", default="profile.html")
    ren.set_defaults(func=_cmd_render)

    diff = sub.add_parser("diff", help="compare two saved JSON profile snapshots")
    diff.add_argument("before")
    diff.add_argument("after")
    diff.add_argument("--top", type=int, default=20)
    diff.add_argument("--min-delta", type=float, default=0.05)
    diff.set_defaults(func=_cmd_diff)

    return parser


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--" in raw:
        idx = raw.index("--")
        cli_args, extra_args = raw[:idx], raw[idx + 1 :]
    else:
        cli_args, extra_args = raw, []
    args = build_parser().parse_args(cli_args)
    args.script_args = extra_args
    args.module_args = extra_args
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
