"""Every check must accept a correct shape and reject a broken one."""

import manifold3d as m
import numpy as np
import pytest

import shapes as s
from scene_builder.checks.closed_mesh import check_closed_mesh
from scene_builder.checks.contact import check_contact
from scene_builder.checks.counts_and_spacing import check_apart, check_handrail, check_shelves
from scene_builder.checks.one_piece import check_one_piece
from scene_builder.checks.overlap import check_overlap
from scene_builder.checks.position import check_enclosed
from scene_builder.checks.printable import check_fits_printer, check_walls, thinnest_wall
from scene_builder.checks.prompt_coverage import coverage_problems
from scene_builder.checks.round_trip import check_round_trip
from scene_builder.checks.run_all_checks import check_object
from scene_builder.checks.size import check_size
from scene_builder.checks.through_holes import check_hole, check_opening, hole_count
from scene_builder.contracts.agent_messages import AuditList
from scene_builder.contracts.check_results import failed
from scene_builder.contracts.scene_plan import Feature, ScenePlan
from scene_builder.geometry.joining import join
from scene_builder.geometry.meshes import placed
from scene_builder.geometry.stl_files import write_stl
from scene_builder.sandbox.code_review import find_lost_parts


def test_closed_mesh():
    good = s.cube_with_hole()
    assert check_closed_mesh(good, "cube").passed
    torn = good.copy()
    torn.update_faces(np.arange(len(torn.faces)) >= 20)
    assert not check_closed_mesh(torn, "cube").passed
    inside_out = good.copy()
    inside_out.invert()
    assert not check_closed_mesh(inside_out, "cube").passed


def test_one_piece_counts_a_cavity_as_part_of_its_solid():
    result = check_one_piece(s.closed_box())
    assert result.passed and "2 separate surfaces" in result.measured
    assert not check_one_piece(s.mesh(s.box(5, 5, 5) + s.box(5, 5, 5).translate((20, 0, 0)))).passed


def test_floating_ball_inside_a_box_is_two_bodies():
    loose = s.closed_box()
    middle = placed(s.ball(20), 0, 0, 10)
    assert not check_one_piece(join([loose, middle])).passed


def test_size_tolerances():
    exact = s.item("cube", 20, 20, 20, stated_axes=["x", "y", "z"])
    assert not failed(check_size(s.mesh(s.box(20.4, 20, 20)), exact))
    assert failed(check_size(s.mesh(s.box(20.6, 20, 20)), exact))
    cat = s.item("cat", 20, 20, 40, stated_axes=["z"], method="organic")
    assert not failed(check_size(s.mesh(s.box(20, 20, 41.9)), cat))
    assert failed(check_size(s.mesh(s.box(20, 20, 42.1)), cat))


@pytest.mark.parametrize("rail", ["left", "right", None])
def test_staircase_is_measured_step_by_step(rail):
    f = Feature(kind="steps", count=10, width=30, height=5, depth=8)
    stairs = s.item("staircase", 30, 80, 50, features=[f])
    results = check_size(s.staircase(rail=rail), stairs)
    assert len(results) == 4 and not failed(results), [r.line() for r in failed(results)]


@pytest.mark.parametrize("bad", [{"steps": 9}, {"rise": 6}, {"run": 9}, {"width": 32}])
def test_wrong_staircase_fails(bad):
    f = Feature(kind="steps", count=10, width=30, height=5, depth=8)
    assert failed(check_size(s.staircase(**bad), s.item("staircase", 30, 80, 50, features=[f])))


def test_handrail_side():
    assert check_handrail(s.staircase(rail="left"), "stairs", "left").passed
    assert not check_handrail(s.staircase(rail="right"), "stairs", "left").passed
    assert not check_handrail(s.staircase(rail=None), "stairs", "left").passed


def test_contact_limit():
    low, high = s.mesh(s.box(20, 20, 3)), s.mesh(s.box(5, 5, 5))
    assert check_contact(placed(high, 0, 0, 2.9), low, "a", "b").passed
    assert check_contact(placed(high, 0, 0, 3.09), low, "a", "b").passed
    assert not check_contact(placed(high, 0, 0, 3.2), low, "a", "b").passed
    assert not check_contact(placed(high, 0, 0, 8), low, "a", "b").passed


def test_overlap_limit():
    low, high = s.mesh(s.box(20, 20, 3)), s.mesh(s.box(5, 5, 5))
    assert check_overlap(placed(high, 0, 0, 2.9), low, "a", "b").passed
    assert not check_overlap(placed(high, 0, 0, 2.6), low, "a", "b").passed


def test_holes_by_count_and_diameter():
    f = Feature(kind="hole", axis="z", diameter=10)
    assert hole_count(s.cube_with_hole()) == 1
    assert not failed(check_hole(s.cube_with_hole(), "cube", f))
    assert failed(check_hole(s.cube_with_hole(hole=12), "cube", f))
    assert failed(check_hole(s.mesh(s.box(20, 20, 20)), "cube", f))
    blind = s.box(20, 20, 20) - m.Manifold.cylinder(15, 5, 5, 96).translate((0, 0, 0))
    assert failed(check_hole(s.mesh(blind), "cube", f))
    assert failed(check_hole(s.cube_with_hole(), "cube", Feature(kind="hole", axis="z", count=2)))


def test_arch_must_be_see_through():
    f = Feature(kind="opening", axis="y")
    assert check_opening(s.gatehouse(), "gate", f).passed
    assert not check_opening(s.gatehouse(blocked=True), "gate", f).passed


@pytest.mark.parametrize("levels", [3, 4, 5])
def test_shelf_levels(levels):
    result = check_shelves(s.bookshelf(levels), "bookshelf", Feature(kind="shelves", count=4))
    assert result.passed == (levels == 4), result.measured


@pytest.mark.parametrize("wall", [0.8, 1.2, 1.5, 3.0])
def test_wall_thickness_is_measured(wall):
    assert thinnest_wall(s.closed_box(wall=wall)) == pytest.approx(wall, abs=0.05)
    assert check_walls(s.closed_box(wall=wall), "box").passed == (wall >= 1.2)


def test_no_false_alarm_on_solid_shapes():
    for shape in (s.ball(20), s.gatehouse(), s.staircase(), s.cube_with_hole(), s.mesh(m.Manifold.cylinder(20, 8, 1))):
        assert check_walls(shape, "shape").passed, check_walls(shape, "shape").measured


def test_printer_limit():
    assert check_fits_printer(s.mesh(s.box(200, 10, 10))).passed
    assert not check_fits_printer(s.mesh(s.box(201, 10, 10))).passed


def test_enclosed():
    inner = placed(s.ball(37), 0, 0, 1.1)
    assert check_enclosed(inner, s.closed_box(), "ball", "box").passed
    open_box = s.mesh(s.box(40, 40, 40) - s.box(37, 37, 40).translate((0, 0, 2)))
    assert not check_enclosed(inner, open_box, "ball", "box").passed


def test_apart():
    a, b = s.mesh(s.box(5, 5, 5)), s.mesh(s.box(5, 5, 5))
    assert check_apart(a, placed(b, 8, 0, 0), "a", "b").passed
    assert not check_apart(a, placed(b, 5, 0, 0), "a", "b").passed


def test_round_trip(tmp_path):
    scene = join([s.mesh(s.box(60, 60, 3)), placed(s.gatehouse(), 0, 0, 2.9)])
    write_stl(tmp_path / "scene.stl", scene)
    assert check_round_trip(tmp_path / "scene.stl").passed
    (tmp_path / "scene.stl").write_bytes(b"solid nothing")
    assert not check_round_trip(tmp_path / "scene.stl").passed


def test_invented_objects_are_found():
    plan = ScenePlan(objects=[s.item("bridge", 100, 30, 30), s.item("mushroom_1", 10, 10, 10)])
    audit = AuditList.model_validate({"items": [{"item": "bridge", "count": 1}, {"item": "duck", "count": 1}]})
    found = coverage_problems(audit, plan, plan.names(), "a long bridge")
    assert found == ["the prompt never asks for mushroom_1: remove it"], "an invented audit item must be ignored too"


def test_a_plate_can_be_an_object():
    plan = ScenePlan(objects=[s.item("plate", 60, 40, 5)])
    audit = AuditList.model_validate({"items": [{"item": "plate", "count": 1}]})
    assert coverage_problems(audit, plan, plan.names(), "a plate with four holes") == []


def crossing_block(blocked: bool) -> list:
    along = m.Manifold.cylinder(100, 6, 6, 64).translate((0, 0, -50)).rotate((0, 90, 0)).translate((0, 0, 15))
    down = m.Manifold.cylinder(100, 3, 3, 64).translate((-20, 0, 18 if blocked else -50))
    solid = s.mesh(s.box(60, 30, 30).translate((0, 0, 15)) - along - down)
    holes = [{"kind": "hole", "axis": "x", "diameter": 12}, {"kind": "hole", "axis": "z", "diameter": 6}]
    return check_object(solid, s.item("block", 60, 30, 30, features=holes))


def test_two_crossing_holes_are_accepted():
    assert not failed(crossing_block(blocked=False))


def test_a_blocked_crossing_hole_is_found():
    assert "through_holes" in {r.check for r in failed(crossing_block(blocked=True))}


def test_open_edges_are_located():
    torn = s.mesh(s.box(20, 20, 20))
    torn.update_faces(np.arange(len(torn.faces)) > 0)
    assert "Bad edges are near x" in check_closed_mesh(torn, "cube").advice


def test_parts_lost_in_a_loop_are_found():
    lost = "for x in (-9, 9):\n    result = Pos(x, 0, 0) * Box(2, 2, 9)\nresult += Box(20, 20, 2)"
    assert "Line 2" in find_lost_parts(lost)
    for good in (
        "result = Box(20, 20, 2)\nfor x in (-9, 9):\n    result += Pos(x, 0, 0) * Box(2, 2, 9)",
        "result = Box(9, 9, 9)\nfor x in (1, 2):\n    leg = Pos(x, 0, 0) * Box(2, 2, 9)\n    result = result + leg",
        "legs = []\nfor x in (1, 2):\n    angle = math.sin(x)\n    legs.append(Pos(angle, 0, 0) * Box(1, 1, 1))",
    ):
        assert find_lost_parts(good) == ""
