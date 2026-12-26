"""Reads AI-written code before it runs and finds one common slip: parts that are overwritten in a loop."""

from __future__ import annotations

import ast

SHAPES = {"Box", "Cylinder", "Sphere", "Cone", "Torus", "extrude", "Pos", "Rot"}


def find_lost_parts(code: str) -> str:
    """`result = leg` in a loop keeps only the last leg. Such code runs well, but a table then has one leg."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ""  # The sandbox reports this better.
    for loop in ast.walk(tree):
        if not isinstance(loop, ast.For):
            continue
        read = {n.id for n in ast.walk(loop) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        for step in ast.walk(loop):
            if not isinstance(step, ast.Assign) or not _makes_a_shape(step.value):
                continue
            for target in step.targets:
                if isinstance(target, ast.Name) and target.id not in read:
                    return (
                        f"Line {step.lineno}: `{target.id} = ...` inside a loop overwrites the earlier parts, "
                        "so only the last part remains. Start with one solid before the loop and use `result += ...` "
                        "inside it."
                    )
    return ""


def _makes_a_shape(value: ast.expr) -> bool:
    calls = (n.func for n in ast.walk(value) if isinstance(n, ast.Call))
    return any(isinstance(f, ast.Name) and f.id in SHAPES for f in calls)
