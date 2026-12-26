"""Check: scene.stl loads again from disk and still passes the closed-mesh and one-piece checks."""

from pathlib import Path

from ..contracts.check_results import CheckResult
from ..geometry.stl_files import read_stl
from .closed_mesh import check_closed_mesh
from .one_piece import check_one_piece


def check_round_trip(path: Path) -> CheckResult:
    try:
        mesh = read_stl(path)
        parts = [check_closed_mesh(mesh, "scene"), check_one_piece(mesh)]
        passed, measured = all(p.passed for p in parts), "; ".join(p.measured for p in parts)
    except (OSError, ValueError) as error:
        passed, measured = False, f"could not be loaded: {error}"
    return CheckResult(
        check="round_trip",
        applied_to="scene.stl",
        passed=passed,
        measured=measured,
        limit="loads, closed, one solid body",
        advice="Assemble the scene again.",
    )
