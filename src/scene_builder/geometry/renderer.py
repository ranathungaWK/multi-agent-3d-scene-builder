"""Draws the finished scene with the processor only. Makes outside and cut-away views."""

from __future__ import annotations

import io
from typing import Any

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from .meshes import to_manifold, to_trimesh

COLOURS = [
    ("grey", (176, 180, 186)),
    ("orange", (232, 141, 54)),
    ("blue", (74, 128, 201)),
    ("green", (86, 163, 92)),
    ("red", (204, 80, 74)),
    ("purple", (145, 104, 189)),
    ("yellow", (222, 190, 62)),
    ("teal", (64, 168, 168)),
    ("pink", (222, 130, 170)),
    ("brown", (146, 104, 74)),
    ("lime", (160, 196, 70)),
    ("navy", (60, 74, 130)),
]
VIEWS = {
    "front_right": (-60.0, 28.0),
    "back_left": (120.0, 28.0),
    "front": (-90.0, 6.0),
    "top": (-90.0, 89.0),
}


def render(
    mesh: trimesh.Trimesh, parts: dict[str, trimesh.Trimesh], view: str, size: int = 512, label: str = ""
) -> bytes:
    """One PNG. The shape comes from the finished scene, and the colours show which object is where."""
    turn, lift = np.radians(VIEWS[view])
    back = np.array([np.cos(lift) * np.cos(turn), np.cos(lift) * np.sin(turn), np.sin(lift)])
    right = np.array([-np.sin(turn), np.cos(turn), 0.0])
    up = np.cross(back, right)
    centre = mesh.bounds.mean(axis=0)
    corners = trimesh.bounds.corners(mesh.bounds) - centre
    reach = 1.06 * max(np.abs(corners @ right).max(), np.abs(corners @ up).max())
    far = float(np.linalg.norm(mesh.extents)) + 10

    n = size * 2
    line = np.linspace(-reach, reach, n)
    gx, gy = np.meshgrid(line, -line)
    origins = centre + back * far + gx.reshape(-1, 1) * right + gy.reshape(-1, 1) * up
    ways = np.tile(-back, (n * n, 1))
    face, ray = mesh.ray.intersects_id(origins, ways, multiple_hits=False)[:2]

    normals = np.zeros((n * n, 3))
    normals[ray] = mesh.face_normals[face]
    light = back * 0.55 + up * 0.65 + right * 0.35
    light /= np.linalg.norm(light)
    shade = np.clip(0.38 + 0.62 * np.clip(normals @ light, 0, 1), 0, 1)

    names = list(parts)
    together: Any = trimesh.util.concatenate([parts[k] for k in names])
    owner = np.concatenate([np.full(len(parts[k].faces), i) for i, k in enumerate(names)])
    pf, pr = together.ray.intersects_id(origins, ways, multiple_hits=False)[:2]
    who = np.full(n * n, -1)
    who[pr] = owner[pf]
    palette = np.array([COLOURS[i % len(COLOURS)][1] for i in range(len(names))] + [(200, 200, 200)], float)

    hit = np.zeros(n * n, bool)
    hit[ray] = True
    colour = palette[who] * shade[:, None]
    picture = np.where(hit[:, None], colour, 255.0).reshape(n, n, 3)

    normal_map, hit_map = normals.reshape(n, n, 3), hit.reshape(n, n)
    edge = np.zeros((n, n), bool)
    for axis in (0, 1):
        crease = (normal_map * np.roll(normal_map, 1, axis)).sum(axis=2) < 0.75
        border = hit_map != np.roll(hit_map, 1, axis)
        edge |= (crease & hit_map & np.roll(hit_map, 1, axis)) | border
    picture[edge] *= 0.35
    image = Image.fromarray(picture.astype(np.uint8)).resize((size, size), Image.Resampling.LANCZOS)
    ImageDraw.Draw(image).text((8, 6), label or view.replace("_", " "), fill=(20, 20, 20))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def cut_open(mesh: trimesh.Trimesh, y: float) -> trimesh.Trimesh:
    """Removes everything in front of y, so the inside can be seen."""
    return to_trimesh(to_manifold(mesh).trim_by_plane((0, 1, 0), y))


def legend(names: list[str]) -> str:
    return ", ".join(f"{name} = {COLOURS[i % len(COLOURS)][0]}" for i, name in enumerate(names))


def all_views(
    mesh: trimesh.Trimesh, parts: dict[str, trimesh.Trimesh], hollow: list[str], size: int = 512
) -> dict[str, bytes]:
    """Four outside views, plus one cut-away view through each hollow or enclosing object (at most two)."""
    images = {view: render(mesh, parts, view, size) for view in VIEWS}
    for name in hollow[:2]:
        y = float(parts[name].bounds.mean(axis=0)[1])
        opened = {}
        for key, part in parts.items():
            if part.bounds[1][1] > y + 0.01:
                opened[key] = cut_open(part, y) if part.bounds[0][1] < y else part
        order = {key: opened.get(key, trimesh.Trimesh()) for key in parts}
        images[f"cut_{name}"] = render(cut_open(mesh, y), order, "front", size, f"cut open: inside of {name}")
    return images
