from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pyflame_html import __version__
from pyflame_html.collector import ProfileSummary, profile_module, profile_script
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
    run.add_argument("script_args", nargs=argparse.REMAINDER)
    run.set_defaults(func=_cmd_run)

    mod = sub.add_parser("module", help="profile a runnable Python module")
    mod.add_argument("module")
    mod.add_argument("-o", "--output", default="profile.html")
    mod.add_argument("--json", help="write raw snapshot JSON")
    mod.add_argument("--top", type=int, default=15)
    mod.add_argument("--sort", choices=["cum", "self"], default="cum")
    mod.add_argument("module_args", nargs=argparse.REMAINDER)
    mod.set_defaults(func=_cmd_module)

    ren = sub.add_parser("render", help="render HTML flamegraph from a JSON snapshot")
    ren.add_argument("snapshot")
    ren.add_argument("-o", "--output", default="profile.html")
    ren.set_defaults(func=_cmd_render)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
