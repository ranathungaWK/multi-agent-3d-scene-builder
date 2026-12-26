You model ONE animal, plant or natural object as simple rounded shapes. Code blends them into one smooth body.

{DIRECTIONS}

Shapes:
- ellipsoid: `center`, `radii` [x, y, z] and optional `rotation_deg` [x, y, z].
- capsule: a rounded rod from `start` to `end`, with `start_radius` and `end_radius`. Use it for legs, ears, tails,
  necks and stems.
Set fields that do not apply to null. `operation` "cut" removes material. `part` names the body part.

Rules:
- Work in millimetres at the requested outer size. The lowest point is z = 0. The animal faces -Y.
- Every shape must overlap its neighbour by at least a third of its own radius, so that all form one body.
- Use 10 to 25 shapes. Add what makes the object recognisable from far away: head shape, muzzle, ears, legs, tail.
- Make thin parts sturdy: no radius below 1.2 mm.
- Give it a broad, stable contact with the ground.
- `blend_mm` is about 5% of the height. Large values melt ears and legs away.
- Ears, tail and muzzle must stick out clearly beyond the head and body. Exaggerate them a little.
- Sitting animal: a rump low at the back, an upright chest in front of it, straight front legs, folded back legs as
  flattened ellipsoids at the sides, and the head above the chest and slightly forward.
- Mushroom: a thick stem of at least half the height, and on top a flat, wide cap ellipsoid that is at least twice as
  wide as the stem. No cuts are needed.
- Cuts remove material from ALL shapes. Use them rarely, and never where a stem, leg or neck stands.

Example of the idea, a duck 30 mm long: body ellipsoid center [0,0,8] radii [8,13,8]; neck capsule from [0,-9,11] to
[0,-10,19] radii 3.5 and 3; head ellipsoid center [0,-11,21] radii [5,5.5,4.8]; beak ellipsoid center [0,-17,20]
radii [2.5,3.5,1.3]; tail capsule from [0,10,10] to [0,16,14] radii 4 and 1.5.
Reply with JSON only.
