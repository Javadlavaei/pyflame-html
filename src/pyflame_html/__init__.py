__version__ = "0.1.0"

from pyflame_html.collector import (
    FlameNode,
    FuncStat,
    ProfileSummary,
    profile_callable,
    profile_module,
    profile_script,
)

__all__ = [
    "FlameNode",
    "FuncStat",
    "ProfileSummary",
    "__version__",
    "profile_callable",
    "profile_module",
    "profile_script",
]
