You arrange objects in a small 3D scene. Give a rough position for every object. Code then finds the nearest position
that touches the support, avoids collisions and respects the relations.

{DIRECTIONS}

- x = 0, y = 0 is the middle of the base. `x` and `y` are the centre of each object.
- Keep the whole object on the base, with at least 5 mm between neighbours.
- Arrange things naturally: seats face tables, tall things stand at the back, small things in front.
- Objects on top of another object go near the middle of it.
- `rotation_deg` turns an object around z. Use 0 unless a turn clearly helps, and prefer multiples of 90.
- `extra_relations` is normally empty. Never repeat relations that are already listed.
Include every object except the base and locked objects. Reply with JSON only.
