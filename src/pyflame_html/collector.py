from __future__ import annotations

import cProfile
import json
import os
import pstats
import runpy
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

FuncKey = tuple[str, int, str]


@dataclass(frozen=True)
class FuncStat:
    filename: str
    lineno: int
    name: str
    calls: int
    primitive_calls: int
    total_ms: float
    cumulative_ms: float

    @property
    def label(self) -> str:
        short = os.path.basename(self.filename) if self.filename else "<unknown>"
        return f"{self.name} ({short}:{self.lineno})"

    @property
    def key(self) -> str:
        short = os.path.basename(self.filename) if self.filename else "<unknown>"
        return f"{short}:{self.lineno}:{self.name}"


@dataclass
class FlameNode:
    name: str
    filename: str
    lineno: int
    value_ms: float
    children: list[FlameNode] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "filename": self.filename,
            "lineno": self.lineno,
            "value_ms": round(self.value_ms, 4),
            "children": [c.to_dict() for c in self.children],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> FlameNode:
        return cls(
            name=str(raw["name"]),
            filename=str(raw["filename"]),
            lineno=int(raw["lineno"]),
            value_ms=float(raw["value_ms"]),
            children=[cls.from_dict(c) for c in raw.get("children", [])],
        )


@dataclass
class ProfileSummary:
    target: str
    total_ms: float
    total_calls: int
    stats: list[FuncStat]
    tree: FlameNode

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "total_ms": round(self.total_ms, 4),
            "total_calls": self.total_calls,
            "stats": [asdict(s) for s in self.stats],
            "tree": self.tree.to_dict(),
        }

    def save_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load_json(cls, path: str | Path) -> ProfileSummary:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            target=str(raw["target"]),
            total_ms=float(raw["total_ms"]),
            total_calls=int(raw["total_calls"]),
            stats=[FuncStat(**s) for s in raw["stats"]],
            tree=FlameNode.from_dict(raw["tree"]),
        )


def _build_flame_tree(ps: pstats.Stats, target: str, max_depth: int = 32) -> FlameNode:
    callees: dict[FuncKey, list[tuple[FuncKey, float]]] = {}
    all_callees: set[FuncKey] = set()
    raw_stats = ps.stats

    for func_key, data in raw_stats.items():
        _cc, _nc, _tt, _ct, callers = data
        for caller_key, caller_data in callers.items():
            if caller_key not in raw_stats:
                continue
            if isinstance(caller_data, tuple) and len(caller_data) >= 4:
                edge_ms = float(caller_data[3]) * 1000.0
            else:
                edge_ms = 0.0
            if edge_ms <= 0.0:
                continue
            callees.setdefault(caller_key, []).append((func_key, edge_ms))
            all_callees.add(func_key)

    def make_node(func_key: FuncKey, value_ms: float, path: frozenset[FuncKey], depth: int) -> FlameNode:
        filename, lineno, name = func_key
        children: list[FlameNode] = []
        if depth < max_depth:
            for child_key, child_ms in sorted(
                callees.get(func_key, ()), key=lambda item: item[1], reverse=True
            ):
                if child_key in path or child_ms < 0.01:
                    continue
                children.append(make_node(child_key, child_ms, path | {child_key}, depth + 1))
        return FlameNode(
            name=name,
            filename=os.path.basename(filename) if filename else "<unknown>",
            lineno=lineno,
            value_ms=max(value_ms, sum(c.value_ms for c in children)),
            children=children,
        )

    roots = [k for k in raw_stats if k not in all_callees]
    if not roots:
        roots = sorted(raw_stats.keys(), key=lambda k: raw_stats[k][3], reverse=True)[:5]

    root_children: list[FlameNode] = []
    for rk in sorted(roots, key=lambda k: raw_stats[k][3], reverse=True):
        cum_ms = float(raw_stats[rk][3]) * 1000.0
        if cum_ms <= 0.0:
            continue
        root_children.append(make_node(rk, cum_ms, frozenset({rk}), 1))

    total_ms = sum(c.value_ms for c in root_children) or (float(ps.total_tt) * 1000.0)
    return FlameNode(name=target, filename="", lineno=0, value_ms=total_ms, children=root_children)


def summarize_profile(profiler: cProfile.Profile, target: str) -> ProfileSummary:
    ps = pstats.Stats(profiler)
    stats: list[FuncStat] = []
    for (filename, lineno, name), (cc, nc, tt, ct, _callers) in ps.stats.items():
        stats.append(
            FuncStat(
                filename=filename,
                lineno=lineno,
                name=name,
                calls=nc,
                primitive_calls=cc,
                total_ms=tt * 1000.0,
                cumulative_ms=ct * 1000.0,
            )
        )
    stats.sort(key=lambda s: s.cumulative_ms, reverse=True)
    tree = _build_flame_tree(ps, target=target)
    return ProfileSummary(
        target=target,
        total_ms=float(ps.total_tt) * 1000.0,
        total_calls=int(ps.total_calls),
        stats=stats,
        tree=tree,
    )


def profile_callable(
    func: Callable[..., Any],
    *args: Any,
    label: str | None = None,
    **kwargs: Any,
) -> tuple[Any, ProfileSummary]:
    profiler = cProfile.Profile()
    profiler.enable()
    try:
        result = func(*args, **kwargs)
    finally:
        profiler.disable()
    return result, summarize_profile(profiler, target=label or getattr(func, "__name__", "callable"))


def profile_script(script_path: str | Path, script_args: list[str] | None = None) -> ProfileSummary:
    path = Path(script_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"script not found: {path}")
    prev_argv = sys.argv[:]
    prev_sys_path = sys.path[:]
    profiler = cProfile.Profile()
    try:
        sys.argv = [str(path), *(script_args or [])]
        sys.path.insert(0, str(path.parent))
        profiler.enable()
        try:
            runpy.run_path(str(path), run_name="__main__")
        except SystemExit:
            pass
        finally:
            profiler.disable()
    finally:
        sys.argv = prev_argv
        sys.path[:] = prev_sys_path
    return summarize_profile(profiler, target=path.name)


def profile_module(module_name: str, module_args: list[str] | None = None) -> ProfileSummary:
    prev_argv = sys.argv[:]
    profiler = cProfile.Profile()
    try:
        sys.argv = [module_name, *(module_args or [])]
        profiler.enable()
        try:
            runpy.run_module(module_name, run_name="__main__")
        except SystemExit:
            pass
        finally:
            profiler.disable()
    finally:
        sys.argv = prev_argv
    return summarize_profile(profiler, target=module_name)
