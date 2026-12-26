"""Simple shapes with known answers, shared by the tests."""

import manifold3d as m
import trimesh

from scene_builder.contracts.scene_plan import SceneObject, Size
from scene_builder.geometry.meshes import centred, to_trimesh


def box(x, y, z):
    return m.Manifold.cube((x, y, z), True)


def mesh(solid) -> trimesh.Trimesh:
    return centred(to_trimesh(solid))


def cube_with_hole(size=20.0, hole=10.0, depth=60.0):
    return mesh(box(size, size, size) - m.Manifold.cylinder(depth, hole / 2, hole / 2, 96, True))


def closed_box(size=40.0, wall=1.2):
    inner = size - 2 * wall
    return mesh(box(size, size, size) - box(inner, inner, inner))


def staircase(steps=10, rail="left", width=30, rise=5, run=8):
    solids = [m.Manifold.cube((width, (steps - i) * run, rise)).translate((0, i * run, i * rise)) for i in range(steps)]
    if rail:
        x = -1.9 if rail == "left" else width - 0.1
        solids.append(m.Manifold.cube((2, steps * run, steps * rise + 12)).translate((x, 0, 0)))
    return mesh(m.Manifold.batch_boolean(solids, m.OpType.Add))


def bookshelf(levels=4, w=40, d=12, h=60, t=2.0):
    solid = box(w, d, h)
    gap = (h - (levels + 1) * t) / levels
    for i in range(levels):
        z = -h / 2 + t + gap / 2 + i * (gap + t)
        solid -= box(w - 2 * t, d, gap).translate((0, -t, z))
    return mesh(solid)


def gatehouse(blocked=False):
    wall = box(40, 6, 30).translate((0, 0, 15))
    for x in range(-18, 19, 6):
        wall += box(3, 6, 4).translate((x, 0, 31.9))
    wall -= box(12, 3 if blocked else 20, 18).translate((0, -2 if blocked else 0, 9))
    for x in (-22, 22):
        wall += m.Manifold.cylinder(40, 7, 7, 64).translate((x, 0, 0))
    return mesh(wall)


def ball(d):
    return mesh(m.Manifold.sphere(d / 2, 96))


def item(name, x, y, z, **more) -> SceneObject:
    data = {"group": name.rstrip("_0123456789"), "method": "cad", "description": name, **more}
    return SceneObject(name=name, size_mm=Size(x=x, y=y, z=z), **data)
