"""
The ground of the ash plains: one function of (x, z) used three ways - the 16-bit heightmap the engine's Terrain
component reads, the terrain's mesh (terrain_generator.py, Blender) and the height of everything build_scene.py places
on it. Gentle hills, a flat old road south from the crypt's gate, flat ground around the camps, the plains bonfire and
the Chain Warden's arena, mountains rising at the edges (the world's natural walls)

    python Projects/GraveCrown/Tools/terrain_map.py      # writes res/Terrain/plains_height.png
"""

import math
import os

# (reaching 40 m south of the Warden's court, so its mountains rise behind the court's walls, not inside it)
CENTER_X, CENTER_Z = 0.0, -105.0
SIZE_X, SIZE_Z = 200.0, 220.0
HEIGHT_SCALE = 26.0
PIXELS_X, PIXELS_Z = 401, 441

# Flat places: (x, z, radius of the flat middle, radius where the hills are back)
FLAT = [(0.0, -146.0, 30.0, 40.0),     # the arena
        (-10.0, -48.0, 6.0, 14.0),     # the plains bonfire
        (14.0, -28.0, 8.0, 16.0), (-18.0, -78.0, 8.0, 16.0), (16.0, -96.0, 8.0, 16.0)]  # camps
ROAD_HALF_WIDTH, ROAD_EDGE = 5.0, 12.0
CRYPT_APRON_Z = -6.0                   # flat in front of the crypt's walls (north of this)


# The sunken monastery (build_scene.add_monastery): a ruined church sunk into the hill west of the old road, its floor at
# the plains' floor (0) and the hill banked up round its walls; its portal faces the road (east), a stair runs down to it
# from a little forecourt 2 m up. Its own frame: u along +Z (north), v into the church (west, -X) from the portal's line
MONASTERY_DOOR = (-20.0, -20.0)
# Its rooms with their walls (u from, u to, v from, v to): the nave, the abbot's hall beyond it, the bell chapel off the
# nave's north side, the reliquary off its south side
MONASTERY_ROOMS = ((-8.5, 8.5, -0.8, 20.5), (-8.5, 8.5, 19.5, 36.5), (7.5, 16.5, 3.5, 12.5), (-16.5, -7.5, 11.5, 20.5))
# The stair down to the portal (mon_stair: its 1.5 m landing 2 m up, then five steps down to the threshold) and the
# forecourt before it
MONASTERY_STAIR = (-4.75, -0.8)        # v from, to
MONASTERY_STAIR_HALF = 2.3             # u: half its width
MONASTERY_FORECOURT = (-6.6, -4.75)    # v: flat, 2 m up, as wide as the braziers
# (down to the plains' own ground over this many meters before it: by the road's west edge (x -10, v -10) the ground is
# the plains' own again - the undead rider's lane (build_scene.RIDER_LANE, x -9..-3) stays as it was)
MONASTERY_FORECOURT_SLOPE = 3.4
MONASTERY_FORECOURT_HALF = 4.6
MONASTERY_TOP = 2.0                    # the landing's and the forecourt's height
MONASTERY_BANK = 4.6                   # the earth heaped against its side and back walls (m)
MONASTERY_BANK_FRONT = 3.2             # and against its facade


def monastery_local(x, z):
    return z - MONASTERY_DOOR[1], MONASTERY_DOOR[0] - x


def monastery_world(u, v):
    return MONASTERY_DOOR[0] - v, MONASTERY_DOOR[1] + u


def monastery_distance(x, z):
    """Meters from (x, z) to the nearest of the monastery's rooms (0 inside one)"""
    u, v = monastery_local(x, z)
    best = 1e9
    for u0, u1, v0, v1 in MONASTERY_ROOMS:
        du = max(u0 - u, 0.0, u - u1)
        dv = max(v0 - v, 0.0, v - v1)
        best = min(best, math.hypot(du, dv))
    return best


def monastery_ground(x, z, natural):
    """The plains' height changed round the monastery: 0 in its rooms (and 0.6 m past their walls, so the ground's
    1 m mesh never rises inside them; the facade's own thickness hides the ground's rise in front of it), the stair's
    slope, the forecourt, a bank of earth round the walls"""
    u, v = monastery_local(x, z)
    if v > MONASTERY_STAIR[1] - 0.01 and monastery_distance(x, z) < 0.6:
        return 0.0
    # the stair: the landing, then its steps down to the threshold (the slope under the steps' edges)
    if abs(u) <= MONASTERY_STAIR_HALF and MONASTERY_STAIR[0] <= v <= MONASTERY_STAIR[1]:
        landing_end = MONASTERY_STAIR[0] + 1.5
        if v <= landing_end:
            return MONASTERY_TOP
        t = (v - landing_end) / (MONASTERY_STAIR[1] - landing_end)
        return MONASTERY_TOP * 0.92 + (0.2 - MONASTERY_TOP * 0.92) * t
    # a bank of earth heaped against the walls, the natural hill where it is higher: 4.6 m up the side and back walls (the
    # church sunk into the hill to its windows), 3.2 m against the facade either side of the stair, so the portal and
    # its windows still read from the road (the QA, 2026-12-14: at 2.6 m it stood "a box on the sand")
    height = MONASTERY_BANK_FRONT + (MONASTERY_BANK - MONASTERY_BANK_FRONT) * smooth(-1.0, 3.0, v)
    bank = max(natural, height * (1.0 - smooth(1.0, 9.0, monastery_distance(x, z))))
    # the forecourt before the stair: flat, then down into the plains towards the road
    if v < MONASTERY_STAIR[0] + 0.01 and abs(u) < MONASTERY_FORECOURT_HALF + 2.0:
        court = MONASTERY_TOP if v >= MONASTERY_FORECOURT[0] else MONASTERY_TOP + (natural - MONASTERY_TOP) * smooth(MONASTERY_FORECOURT[0], MONASTERY_FORECOURT[0] - MONASTERY_FORECOURT_SLOPE, v)
        side = smooth(MONASTERY_FORECOURT_HALF, MONASTERY_FORECOURT_HALF + 2.0, abs(u))
        return court + (bank - court) * side
    # beside the stair: the bank rises from the landing's height
    if abs(u) < MONASTERY_STAIR_HALF + 2.0 and v <= MONASTERY_STAIR[1]:
        side = smooth(MONASTERY_STAIR_HALF, MONASTERY_STAIR_HALF + 2.0, abs(u))
        return MONASTERY_TOP + (max(bank, MONASTERY_TOP) - MONASTERY_TOP) * side
    return bank


def smooth(edge0, edge1, value):
    t = min(max((value - edge0) / (edge1 - edge0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def noise(x, z):
    """Rolling hills: a few waves of different sizes and directions (no randomness: the same map every time)"""
    h = 0.0
    for size, amount, angle in ((47.0, 1.0, 0.3), (23.0, 0.55, 1.4), (11.0, 0.25, 2.6), (71.0, 0.8, 4.1)):
        dx, dz = math.cos(angle), math.sin(angle)
        h += amount * math.sin((x * dx + z * dz) / size * 2.0 * math.pi + angle) * math.cos((x * dz - z * dx) / size * 1.7)
    return h


def height(x, z):
    """Meters above the plains' floor at (x, z)"""
    hills = 1.6 + 1.4 * noise(x, z)                  # 0.. ~4 m
    # Mountains at the edges of the map
    side_edge = smooth(58.0, 95.0, abs(x - CENTER_X))
    far_edge = smooth(SIZE_Z * 0.5 - 30.0, SIZE_Z * 0.5 + 5.0, abs(z - CENTER_Z))
    if z > CENTER_Z:
        # The north edge is the crypt's side: rock beside its walls, an open way out of its gate
        far_edge *= smooth(16.0, 30.0, abs(x))
    edge = max(side_edge, far_edge)
    mountains = edge * (16.0 + 6.0 * noise(x * 1.7 + 30.0, z * 1.3))
    flatten = 1.0
    flatten = min(flatten, smooth(ROAD_HALF_WIDTH, ROAD_EDGE, abs(x)))
    if z > CRYPT_APRON_Z - 10.0:
        flatten = min(flatten, smooth(0.0, 10.0, CRYPT_APRON_Z - z))
    for fx, fz, inner, outer in FLAT:
        flatten = min(flatten, smooth(inner, outer, math.hypot(x - fx, z - fz)))
    # Mountains stay even where the ground is flattened near the edges (the arena's back wall of rock)
    natural = max(0.0, hills * flatten + mountains * max(flatten, edge))
    if monastery_distance(x, z) < 16.0:
        return monastery_ground(x, z, natural)
    return natural


def write_heightmap(path):
    import numpy
    from PIL import Image
    pixels = numpy.zeros((PIXELS_Z, PIXELS_X), dtype=numpy.uint16)
    for row in range(PIXELS_Z):
        z = CENTER_Z - SIZE_Z * 0.5 + SIZE_Z * row / (PIXELS_Z - 1)
        for column in range(PIXELS_X):
            x = CENTER_X - SIZE_X * 0.5 + SIZE_X * column / (PIXELS_X - 1)
            pixels[row, column] = int(round(min(max(height(x, z) / HEIGHT_SCALE, 0.0), 1.0) * 65535))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(pixels).save(path)
    print("HEIGHTMAP {} ({}x{}, highest {:.1f} m)".format(path, PIXELS_X, PIXELS_Z, pixels.max() / 65535 * HEIGHT_SCALE))


if __name__ == "__main__":
    write_heightmap(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "res", "Terrain",
                                                  "plains_height.png")))
