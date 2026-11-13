"""Street-magic character meshes. Coordinates are (horizontal, depth, elevation)."""

import math


class _Mesh:
    """Local coordinates keep accessories attached while a figure moves and scales."""

    def __init__(self, renderer, origin, scale=1):
        self.r = renderer
        self.x, self.z, self.h = origin
        self.s = scale

    def point(self, x, z, h):
        return self.x + x * self.s, self.z + z * self.s, self.h + h * self.s

    def face(self, vertices, color, glow=False):
        self.r.polygon([self.point(*v) for v in vertices], color, glow)

    def box(self, x, z, h, width, depth, height, color, taper=1):
        # The fixed camera sees the roof, the near face and either side.
        a, b = width / 2, depth / 2
        bottom = [(x - a, z - b, h), (x + a, z - b, h), (x + a, z + b, h), (x - a, z + b, h)]
        top = [(x + (px - x) * taper, z + (pz - z) * taper, h + height) for px, pz, _ in bottom]
        for i, j in ((0, 1), (1, 2), (3, 0)):
            self.face((bottom[i], bottom[j], top[j], top[i]), color)
        self.face(top, color)

    def stem(self, x, z, h, radius, height, color, sides=6, tip=None):
        self.r.prism(
            self.point(x, z, h),
            radius * self.s,
            height * self.s,
            color,
            sides,
            None if tip is None else tip * self.s,
        )

    def stripe(self, x, z, h, width, height, color):
        a = width / 2
        self.face(
            ((x - a, z, h), (x + a, z, h), (x + a, z, h + height), (x - a, z, h + height)),
            color,
            True,
        )


def draw_mage(renderer, game):
    """Courier mage: split coat, runed belt, satchel, hood and crystal conductor."""
    x, z, _ = renderer.world(game.player)
    renderer.shadow((x, z, 0.005), 0.48)
    m = _Mesh(renderer, (x, z, 0))
    cloth = {"mint": (46, 162, 151), "gold": (216, 153, 64), "rose": (185, 88, 143)}.get(
        getattr(game, "skin", "mint"), (46, 162, 151)
    )
    navy = (55, 66, 92)
    leather = (108, 71, 56)
    brass = (238, 189, 101)
    skin = (237, 185, 146)
    # Position drives the stride, so rerendering a paused frame preserves its pose.
    step = 0 if renderer.reduced_effects else 0.085 * math.sin(x * 7)
    sway = 0 if renderer.reduced_effects else 0.045 * math.sin(game.elapsed * 2.5)
    latest = max(getattr(game, "last_cast", {}).values(), default=-999)
    lift = (
        0 if renderer.reduced_effects else 0.24 * max(0, min(1, 1 - (game.elapsed - latest) / 0.38))
    )
    for side in (-1, 1):
        offset = side * step
        m.box(side * 0.125, offset - 0.055, 0.012, 0.18, 0.30, 0.14, navy)
        m.box(side * 0.125, offset, 0.145, 0.14, 0.16, 0.31, (66, 78, 100), 1.1)
    m.stem(0, 0, 0.29, 0.31, 0.36, cloth, 7, 0.22)
    m.box(0, 0, 0.60, 0.43, 0.29, 0.38, cloth, 1.15)
    m.face(
        ((-0.23, -0.14, 0.91), (-0.06, -0.17, 0.93), (0.13, -0.16, 0.61), (0.055, -0.17, 0.60)),
        leather,
    )
    m.box(-0.18, -0.135, 0.51, 0.19, 0.13, 0.19, leather)
    m.stripe(-0.18, -0.205, 0.61, 0.12, 0.022, brass)
    m.stem(0, 0, 0.56, 0.235, 0.065, navy, 7)
    m.stripe(0, -0.235, 0.57, 0.09, 0.045, brass)
    m.face(
        (
            (-0.22, 0.02, 0.91),
            (-0.36, 0.045, 0.78),
            (-0.38 + sway, 0.04, 0.48),
            (-0.29, 0.04, 0.60),
        ),
        (235, 111, 91),
    )
    m.stem(0, 0, 0.925, 0.205, 0.095, (228, 119, 98), 7)
    m.box(-0.265, 0, 0.64, 0.15, 0.18, 0.28, navy)
    m.box(-0.27, -0.035, 0.56, 0.125, 0.13, 0.11, skin)
    m.box(0.275, 0, 0.72 + lift * 0.45, 0.16, 0.18, 0.22, navy)
    m.box(0.345, -0.025, 0.73 + lift * 0.6, 0.155, 0.135, 0.115, skin)
    m.stem(0, 0, 1.0, 0.191, 0.275, skin, 7, 0.18)
    m.stripe(0, -0.178, 1.145, 0.24, 0.054, (65, 69, 88))
    for dx in (-0.058, 0.058):
        m.stripe(dx, -0.18, 1.155, 0.056, 0.019, (143, 241, 222))
    m.stem(0, 0, 1.265, 0.31, 0.041, navy, 8)
    m.stem(0, 0, 1.306, 0.205, 0.23, navy, 7, 0.12)
    m.stem(0, 0, 1.307, 0.21, 0.046, brass, 7, 0.19)
    m.face(((-0.13, 0, 1.52), (0.13, 0, 1.52), (0.15, 0.035, 1.74)), navy)
    m.face(((0, -0.12, 1.52), (-0.13, 0, 1.52), (0.15, 0.035, 1.74)), (99, 104, 151))
    staff_x = 0.42
    m.stem(staff_x, -0.05, 0.055 + lift, 0.029, 1.16, leather, 5)
    m.stem(staff_x, -0.05, 1.18 + lift, 0.068, 0.09, brass, 5, 0.10)
    renderer.crystal(m.point(staff_x, -0.05, 1.25 + lift), 0.11, 0.27, (128, 255, 224))
    renderer._staff_tip = m.point(staff_x, -0.05, 1.43 + lift)


def draw_hostile(renderer, enemy, game):
    x, z, _ = renderer.world(enemy.position)
    kind = getattr(enemy, "kind", "spirit")
    if kind == "boss_crystal":
        renderer.disk((x, z, 0.005), 0.35, (69, 66, 91))
        renderer.prism((x, z, 0.02), 0.28, 0.09, (134, 116, 157), 6, 0.24)
        renderer.crystal((x, z, 0.10), 0.29, 0.94, (202, 153, 255))
        return
    tick = 0 if renderer.reduced_effects else game.elapsed * 3 + getattr(enemy, "phase", 0)
    wave = 0 if renderer.reduced_effects else math.sin(tick)
    size = 0.68 if kind == "swarm" else 1.07 if kind == "golem" else 1
    renderer.shadow((x, z, 0.005), 0.34 * size)
    m = _Mesh(renderer, (x, z, 0), size)
    color = {
        "archer": (194, 87, 113),
        "healer": (76, 167, 129),
        "golem": (105, 130, 153),
        "swarm": (149, 121, 217),
    }.get(kind, (146, 111, 183))
    dark = (58, 63, 83)
    amber = (255, 209, 107)
    mint = (182, 255, 209)
    if kind == "swarm":
        # Low sightline and independently beating fins distinguish a swarm at range.
        h = 0.45 + 0.055 * wave
        m.stem(0, 0, h - 0.16, 0.22, 0.30, color, 5, 0.16)
        m.stripe(0, -0.183, h, 0.25, 0.052, amber)
        for d in (-1, 1):
            m.face(
                (
                    (d * 0.12, 0, h),
                    (d * 0.59, 0.09, h + 0.12 + 0.20 * wave),
                    (d * 0.37, -0.06, h - 0.10),
                ),
                (183, 151, 235),
            )
            m.face(
                ((d * 0.12, 0, h), (d * 0.37, -0.06, h - 0.10), (d * 0.18, -0.12, h - 0.18)), dark
            )
        return
    if kind == "golem":
        exposed = game.elapsed < getattr(enemy, "exposed_until", 0)
        for d in (-1, 1):
            m.box(d * 0.175, d * wave * 0.045, 0.025, 0.23, 0.29, 0.36, dark)
            m.box(d * 0.33, 0, 0.44, 0.19, 0.28, 0.37, color)
            m.box(d * 0.34, 0, 0.78, 0.26, 0.34, 0.13, (179, 173, 132))
        m.box(0, 0, 0.32, 0.54, 0.36, 0.53, color, 1.13)
        m.box(0, -0.045, 0.87, 0.34, 0.29, 0.21, dark)
        m.stripe(0, -0.195, 0.953, 0.23, 0.043, amber)
        m.box(0, 0, 1.07, 0.43, 0.34, 0.075, (201, 175, 109), 0.88)
        for d in (-1, 1):
            m.box(d * (0.22 if exposed else 0.113), -0.21, 0.45, 0.21, 0.065, 0.34, (90, 107, 126))
        if exposed:
            m.stripe(0, -0.20, 0.51, 0.22, 0.20, (255, 181, 72))
        else:
            m.stripe(0, -0.252, 0.58, 0.37, 0.045, (219, 188, 113))
        return
    h = 0.13 + 0.045 * wave
    m.stem(0, 0, h, 0.27, 0.47, color, 6, 0.21)
    for d in (-1, 1):
        m.face(
            (
                (d * 0.06, -0.20, h + 0.06),
                (d * 0.22, -0.12, h + 0.10),
                (d * (0.16 + 0.02 * wave), -0.14, h - 0.11),
            ),
            color,
        )
    m.stem(0, 0, h + 0.46, 0.235, 0.29, color, 6, 0.18)
    m.stripe(0, -0.204, h + 0.55, 0.255, 0.105, dark)
    for dx in (-0.07, 0.07):
        m.stripe(dx, -0.208, h + 0.58, 0.065, 0.032, mint if kind == "healer" else amber)
    if kind == "healer":
        m.box(-0.19, -0.16, h + 0.05, 0.16, 0.14, 0.24, (218, 226, 197))
        m.stripe(-0.19, -0.235, h + 0.12, 0.095, 0.03, (68, 151, 112))
        m.stripe(-0.19, -0.236, h + 0.093, 0.03, 0.085, (68, 151, 112))
        m.stripe(0, -0.1, h + 0.85, 0.07, 0.22, mint)
        m.stripe(0, -0.101, h + 0.925, 0.21, 0.07, mint)
    elif getattr(enemy, "shooter", False):
        m.stem(0, 0, h + 0.76, 0.10, 0.21, amber, 4, 0.01)
        m.box(0.24, -0.045, h + 0.18, 0.115, 0.16, 0.27, dark)
        m.face(
            (
                (0.28, -0.16, h + 0.1),
                (0.47, -0.14, h + 0.32),
                (0.31, -0.14, h + 0.57),
                (0.39, -0.17, h + 0.32),
            ),
            amber,
        )
    else:
        m.face(
            ((-0.16, -0.17, h + 0.47), (0.16, -0.17, h + 0.47), (-0.08, -0.205, h + 0.35)),
            (110, 215, 204),
        )


def draw_guardian(renderer, boss, game):
    """Crowned sentinel with cast-brass vanes and a phase-coded reactor."""
    x, z, _ = renderer.world(boss.position)
    renderer.shadow((x, z, 0.005), 0.79)
    t = 0 if renderer.reduced_effects else game.elapsed
    wave = 0 if renderer.reduced_effects else 0.045 * math.sin(t * 2.1)
    m = _Mesh(renderer, (x, z, wave + 0.06))
    brass, slate, shell = (242, 184, 89), (71, 66, 95), (143, 115, 173)
    phase = getattr(game, "boss_phase", "crystal")
    core = {"crystal": (215, 169, 255), "mirror": (128, 235, 245), "storm": (255, 162, 104)}.get(
        phase, brass
    )
    for d in (-1, 1):
        m.box(d * 0.25, -0.04, 0.04, 0.30, 0.41, 0.36, slate, 0.9)
        m.box(d * 0.26, -0.035, 0.38, 0.25, 0.29, 0.31, shell)
        m.box(d * 0.56, 0, 0.53, 0.28, 0.32, 0.49, slate, 1.14)
        m.stem(d * 0.53, 0, 0.96, 0.25, 0.20, shell, 6, 0.20)
        m.face(((d * 0.42, 0, 1.07), (d * 0.81, 0.06, 1.42), (d * 0.63, -0.13, 1.10)), brass)
    m.stem(0, 0.01, 0.55, 0.38, 0.57, shell, 6, 0.53)
    m.stem(0, 0.01, 1.12, 0.5, 0.14, slate, 6, 0.34)
    renderer.crystal(m.point(0, -0.43, 0.74), 0.14, 0.34, core)
    m.box(0, -0.025, 1.24, 0.50, 0.40, 0.33, slate, 0.88)
    m.stripe(0, -0.23, 1.36, 0.36, 0.055, core)
    m.stem(0, 0, 1.58, 0.34, 0.09, brass, 7, 0.38)
    for dx in (-0.255, 0, 0.255):
        m.stem(dx, -0.06, 1.65, 0.102, 0.34 if dx == 0 else 0.22, brass, 4, 0)
    m.stripe(0, -0.34, 1.60, 0.09, 0.055, core)
