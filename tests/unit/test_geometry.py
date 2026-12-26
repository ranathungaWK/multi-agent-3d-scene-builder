"""Placement, conflicts, edits, organic shapes and images."""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import shapes as s
from scene_builder.checks.contact import gap
from scene_builder.checks.overlap import overlap_depth
from scene_builder.checks.run_all_checks import check_object, check_scene
from scene_builder.contracts.agent_messages import OrganicShape, PositionHint
from scene_builder.contracts.check_results import failed
from scene_builder.contracts.scene_plan import Base, Relation, ScenePlan, Size
from scene_builder.geometry.conflict_finder import resolve
from scene_builder.geometry.directions import relation_error
from scene_builder.geometry.joining import join
from scene_builder.geometry.meshes import base_plate, placed, without_crumbs
from scene_builder.geometry.organic_mesher import build_organic
from scene_builder.geometry.placement import PlacementProblem, solve
from scene_builder.geometry.renderer import all_views
from scene_builder.geometry.stl_files import write_stl


def world_of(meshes, places):
    out = {"base": meshes["base"]} if "base" in meshes else {}
    return out | {p.object: placed(meshes[p.object], p.x, p.y, p.z, p.rotation_deg) for p in places}


def test_table_mug_and_cat_scene_passes_every_check(tmp_path):
    plan = resolve(
        ScenePlan(
            base=Base(width=120, depth=80, stated=True),
            objects=[
                s.item("table", 60, 60, 40, stated_axes=["x", "y", "z"]),
                s.item("mug", 10, 8, 10, support="table"),
                s.item("cat", 20, 28, 35, method="organic"),
            ],
            relations=[Relation(subject="cat", kind="beside", target="table")],
        )
    )
    import manifold3d as m

    top = m.Manifold.cylinder(4, 30, 30, 128).translate((0, 0, 36)) + m.Manifold.cylinder(37, 5, 5, 64)
    top += m.Manifold.cylinder(3, 18, 18, 64)
    meshes = {
        "base": base_plate(120, 80, 3), "table": s.mesh(top), "mug": s.mesh(s.box(10, 8, 10)),
        "cat": s.mesh(s.box(20, 28, 35)),
    }  # fmt: skip
    places = solve(plan, meshes, [PositionHint(object="cat", x=0, y=0)])
    world = world_of(meshes, places)
    scene = join(list(world.values()))
    write_stl(tmp_path / "scene.stl", scene)
    results = check_scene(plan, world, scene, tmp_path / "scene.stl", {})
    assert not failed(results), [r.line() for r in failed(results)]
    assert not failed(check_object(meshes["table"], plan.get("table")))


@settings(max_examples=25, deadline=None)
@given(st.lists(st.tuples(st.floats(4, 25), st.floats(4, 25), st.floats(3, 40)), min_size=2, max_size=5),
       st.lists(st.tuples(st.floats(-70, 70), st.floats(-60, 60)), min_size=5, max_size=5))  # fmt: skip
def test_random_scenes_always_touch_and_never_collide(sizes, spots):
    objects = [s.item(f"thing_{i}", *v) for i, v in enumerate(sizes)]
    plan = ScenePlan(base=Base(width=150, depth=120), objects=objects)
    meshes = {"base": base_plate(150, 120, 3)} | {o.name: s.mesh(s.box(*o.size_mm.as_list())) for o in objects}
    hints = [PositionHint(object=o.name, x=spots[i][0], y=spots[i][1]) for i, o in enumerate(objects)]
    world = world_of(meshes, solve(plan, meshes, hints))
    names = [o.name for o in objects]
    for i, a in enumerate(names):
        assert gap(world[a], world["base"]) == 0
        assert overlap_depth(world[a], world["base"]) <= 0.3
        for b in names[i + 1 :]:
            assert gap(world[a], world[b]) > 1.0


def test_impossible_placement_explains_itself():
    plan = ScenePlan(base=Base(width=30, depth=30), objects=[s.item("a", 25, 25, 5), s.item("b", 25, 25, 5)])
    meshes = {"base": base_plate(30, 30, 3), "a": s.mesh(s.box(25, 25, 5)), "b": s.mesh(s.box(25, 25, 5))}
    with pytest.raises(PlacementProblem, match="no free place on base for b"):
        solve(plan, meshes, [])


def test_lamp_moves_to_other_side_and_locked_objects_stay():
    objects = [s.item("sofa", 60, 25, 25), s.item("lamp", 12, 12, 50)]
    meshes = {"base": base_plate(150, 120, 3), "sofa": s.mesh(s.box(60, 25, 25)), "lamp": s.mesh(s.box(12, 12, 50))}
    first = ScenePlan(base=Base(width=150, depth=120), objects=objects)
    places = solve(first, meshes, [PositionHint(object="lamp", x=45, y=20), PositionHint(object="sofa", x=0, y=20)])
    old = {p.object: p for p in places}
    bounds = {n: w.bounds for n, w in world_of(meshes, places).items()}
    rule = Relation(subject="lamp", kind="opposite_side_of", target="sofa")
    second = ScenePlan(base=first.base, objects=objects, relations=[rule])
    mirrored = [PositionHint(object="lamp", x=2 * old["sofa"].x - old["lamp"].x, y=old["lamp"].y)]
    new = {p.object: p for p in solve(second, meshes, mirrored, {"sofa": old["sofa"]}, bounds)}
    assert new["sofa"] == old["sofa"]
    assert old["lamp"].x > 0 > new["lamp"].x


def test_ball_in_box_conflict_makes_the_smaller_change():
    plan = resolve(
        ScenePlan(
            objects=[
                s.item("box", 40, 40, 40, stated_axes=["x"]),
                s.item("ball", 50, 50, 50, stated_axes=["x", "y", "z"], inside="box"),
            ]
        )
    )
    ball, outer = plan.get("ball"), plan.get("box")
    assert plan.conflicts and "50 mm" in plan.conflicts[0].problem
    assert outer.size_mm.x == 40 and ball.size_mm.x == pytest.approx(37.4)
    assert ball.size_mm.x == ball.size_mm.y == ball.size_mm.z
    assert outer.cavity_mm.x == pytest.approx(37.6)
    assert "%" in plan.conflicts[0].rejected_option


def test_too_large_scene_is_scaled_and_reported():
    plan = resolve(ScenePlan(objects=[s.item("tower", 50, 50, 400, stated_axes=["z"])]))
    assert plan.get("tower").size_mm.z <= 200 and 400 in plan.conflicts[0].original_numbers


def test_base_is_added_when_objects_stand_apart():
    plan = resolve(ScenePlan(objects=[s.item("a", 20, 20, 5), s.item("b", 20, 20, 5)]))
    assert plan.base and plan.assumptions


def test_organic_shape_is_closed_and_sized():
    shape = OrganicShape.model_validate(
        {"blend_mm": 3, "blobs": [
            {"part": "body", "shape": "ellipsoid", "center": [0, 0, 10], "radii": [8, 10, 10]},
            {"part": "head", "shape": "ellipsoid", "center": [0, -6, 22], "radii": [6, 6, 6]},
            {"part": "ear", "shape": "capsule", "start": [3, -6, 26], "end": [4, -6, 32], "start_radius": 2},
        ]}
    )  # fmt: skip
    item = s.item("rabbit", 16, 20, 30, stated_axes=["z"], method="organic")
    mesh = build_organic(shape, item.size_mm, item.stated_axes)
    assert not failed(check_object(mesh, item)), [r.line() for r in failed(check_object(mesh, item))]


def test_separate_organic_pieces_are_refused():
    far = {"shape": "ellipsoid", "radii": [5, 5, 5]}
    shape = OrganicShape.model_validate(
        {
            "blend_mm": 1,
            "blobs": [{"part": "a", "center": [0, 0, 0], **far}, {"part": "b", "center": [40, 0, 0], **far}],
        }
    )
    with pytest.raises(ValueError, match="separate pieces"):
        build_organic(shape, s.item("a", 20, 20, 20).size_mm, [])


def test_images_show_the_scene_and_the_inside():
    parts = {"box": s.closed_box(), "ball": placed(s.ball(37), 0, 0, 1.1)}
    images = all_views(join(list(parts.values())), parts, ["box"], size=96)
    assert set(images) == {"front_right", "back_left", "front", "top", "cut_box"}
    assert all(v.startswith(b"\x89PNG") for v in images.values())
    import io

    from PIL import Image

    def orange_share(png):  # The ball is the second colour, orange.
        a = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(int)
        return (a[..., 0] > a[..., 2] + 30).mean()

    assert orange_share(images["front"]) < 0.01 < orange_share(images["cut_box"])


def test_a_cut_may_not_delete_a_whole_part():
    stem = {"part": "stem", "shape": "capsule", "start": [0, 0, 0], "end": [0, 0, 10], "start_radius": 3}
    cap = {"part": "cap", "shape": "ellipsoid", "center": [0, 0, 12], "radii": [6, 6, 6]}
    cut = {"part": "c", "shape": "ellipsoid", "operation": "cut", "center": [0, 0, 3], "radii": [8, 8, 5]}
    shape = OrganicShape.model_validate({"blend_mm": 1, "blobs": [stem, cap, cut]})
    with pytest.raises(ValueError, match="stem"):
        build_organic(shape, Size(x=12, y=12, z=18), [])


def test_handrail_is_added_to_the_planned_width():
    steps = {"kind": "steps", "count": 10, "width": 30, "height": 5, "depth": 8, "handrail_side": "left"}
    plan = resolve(ScenePlan(objects=[s.item("stairs", 30, 80, 65, features=[steps])]))
    assert plan.objects[0].size_mm.x == pytest.approx(31.9)
    assert plan.objects[0].size_mm.z == 65


def test_only_tiny_loose_crumbs_are_removed():
    crumb, part = s.box(1, 1, 1).translate((30, 0, 0)), s.box(8, 8, 8).translate((30, 0, 0))
    assert without_crumbs(s.mesh(s.box(20, 20, 20) + crumb))[1] == 1
    assert without_crumbs(s.mesh(s.box(20, 20, 20) + part))[1] == 0


@pytest.mark.parametrize(("old", "new", "right"), [
    ((-50, -60), (50, -60), True),  # In front and to the left: the other side is the right.
    ((-50, -60), (-50, 60), False),  # Moving it to the back left is not the other side.
    ((5, -50), (5, 50), True),  # Straight in front: the other side is the back.
])  # fmt: skip
def test_the_other_side_means_what_people_mean(old, new, right):
    sofa = np.array([[-30, -10, 0], [30, 10, 25]])
    lamp = [np.array([[x - 5, y - 5, 0], [x + 5, y + 5, 50]]) for x, y in (new, old)]
    assert (relation_error("opposite_side_of", lamp[0], sofa, lamp[1]) == 0) == right
