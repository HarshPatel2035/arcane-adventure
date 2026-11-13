"""An original procedural rooftop set for the fixed perspective arena camera."""

from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
import pygame


# Zenith, horizon, reflected light and interior window light.
SKIES = (
    ((30, 52, 85), (244, 177, 134), (110, 133, 149), (255, 215, 153)),
    ((24, 38, 67), (155, 159, 185), (91, 114, 140), (252, 199, 135)),
    ((47, 68, 91), (228, 199, 164), (133, 149, 147), (255, 221, 153)),
    ((31, 38, 62), (180, 123, 128), (96, 110, 132), (255, 181, 117)),
    ((15, 24, 49), (109, 109, 150), (75, 88, 115), (255, 204, 142)),
)


def mix(a, b, amount):
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def skyline(image, stage, rng):
    w, h = image.get_size()
    zenith, horizon, glass, lamp = SKIES[stage]
    for y in range(h):
        pygame.draw.line(
            image, mix(zenith, horizon, min(1, y / (h * 0.47))), (0, y), (w, y)
        )
    sun = int(w * (0.73 - 0.07 * stage)), int(h * (0.19 + 0.015 * stage))
    for radius in range(28, 0, -1):
        strength = (1 - radius / 29) ** 2
        pygame.draw.circle(
            image,
            mix(mix(zenith, horizon, sun[1] / (h * 0.47)), lamp, strength),
            sun,
            radius,
        )
    pygame.draw.circle(image, mix(lamp, (255, 250, 222), 0.6), sun, 7)
    # Each plane has its own setback widths, atmospheric density and light pattern.
    for depth, (base, low, high, step) in enumerate(
        ((0.38, 16, 39, 4), (0.46, 28, 60, 6), (0.60, 48, 90, 9))
    ):
        x = -40
        while x < w:
            bw = rng.randint(low, high)
            top = int(base * h - rng.uniform(0.07, 0.24) * h)
            ybase = int(base * h)
            pigment = mix(zenith, glass, rng.uniform(0.12, 0.65))
            face = mix(pigment, horizon, (0.57, 0.30, 0.06)[depth])
            side = mix(face, zenith, 0.38)
            right = x + bw
            bevel = max(4, int(bw * 0.19))
            pygame.draw.rect(image, face, (x, top, bw, h - top))
            pygame.draw.polygon(
                image,
                side,
                [
                    (right - bevel, top + 2),
                    (right, top),
                    (right, h),
                    (right - bevel, h),
                ],
            )
            pygame.draw.line(image, mix(face, horizon, 0.45), (x, top), (right, top))
            # Rooftop mechanical penthouses and aerial masts break the repeated roofline.
            pygame.draw.rect(
                image, face, (x + bw // 4, top - bw // 7, bw // 2, bw // 7)
            )
            if rng.random() < 0.34:
                mast = x + bw // 2
                pygame.draw.line(image, side, (mast, top - bw // 2), (mast, top))
                pygame.draw.circle(
                    image, mix(face, (247, 107, 84), 0.8), (mast, top - bw // 2), 1
                )
            grid = rng.choice((True, False))
            for row in range(top + 4, min(h, ybase + 50), step):
                if grid:
                    pygame.draw.line(
                        image, mix(face, side, 0.55), (x, row), (right - bevel, row)
                    )
                stripe = rng.uniform(0.03, 0.26)
                for col in range(x + 3, right - bevel - 2, step):
                    light = (
                        mix(face, lamp, rng.uniform(0.3, 0.75))
                        if rng.random() < stripe
                        else mix(face, glass, rng.uniform(0.12, 0.48))
                    )
                    pygame.draw.rect(
                        image, light, (col, row + 1, step - 2, max(1, step // 2))
                    )
            x = right - rng.randint(0, bevel // 2)


class UrbanRooftopScene:
    """Cache static perspective scenery and leave moving actors to Arena3DRenderer."""

    def __init__(self):
        self._layers = {}
        plate = (
            Path(__file__).resolve().parent
            / "assets"
            / "images"
            / "coastal_skyline.jpg"
        )
        self._photograph = pygame.image.load(str(plate)) if plate.is_file() else None
        concrete = plate.with_name("rooftop_concrete.jpg")
        self._material = None
        if concrete.is_file():
            material = pygame.transform.smoothscale(
                pygame.image.load(str(concrete)), (640, 640)
            )
            self._material = pygame.surfarray.array3d(material)

    def draw(self, renderer, stage=0):
        rect = renderer.rect
        if not rect.width or not rect.height:
            return
        stage = int(stage) % len(SKIES)
        key = rect.size, stage
        if key not in self._layers:
            if len(self._layers) >= len(SKIES):
                self._layers.clear()
            self._layers[key] = self._build(renderer, stage)
        dx, dy = renderer._camera_offset
        target = renderer.screen
        old_clip = target.get_clip()
        try:
            target.set_clip(rect.clip(old_clip))
            target.blit(
                self._layers[key], (rect.x - 5 + round(dx), rect.y - 5 + round(dy))
            )
        finally:
            target.set_clip(old_clip)

    def _build(self, renderer, stage):
        rect = renderer.rect
        image = pygame.Surface((rect.width + 10, rect.height + 10))
        rng = random.Random(971 + stage * 47)
        if self._photograph is None:
            skyline(image, stage, rng)
        else:
            sw, sh = self._photograph.get_size()
            w, h = image.get_size()
            # Show the distant waterfront above the parapet instead of losing
            # most of the towers beneath the playable deck.
            layer_height = max(round(h * 0.57), round(sh * w / sw))
            skyline_image = pygame.transform.smoothscale(
                self._photograph, (w, layer_height)
            )
            y = -round(layer_height * 0.23)
            image.fill((64, 69, 78))
            image.blit(skyline_image, (0, y))
            tint = (
                (255, 249, 239),
                (228, 237, 255),
                (253, 251, 239),
                (255, 220, 206),
                (202, 207, 237),
            )
            image.fill(tint[stage], special_flags=pygame.BLEND_RGB_MULT)
        dx, dy = renderer._camera_offset

        def point(x, z, h=0):
            sx, sy = renderer.project((x, z, h))
            return round(sx - rect.x - dx + 5), round(sy - rect.y - dy + 5)

        def face(color, corners):
            pygame.draw.polygon(image, color, [point(*corner) for corner in corners])

        def line(color, start, end, width=1):
            pygame.draw.line(image, color, point(*start), point(*end), width)

        def box(x, z, width, depth, height, color, bottom=0):
            left, right = x - width / 2, x + width / 2
            front, back = z - depth / 2, z + depth / 2
            top = bottom + height
            for edge, tone in (
                ((left, back, left, front), 0.28),
                ((right, front, right, back), 0.15),
                ((left, front, right, front), 0.33),
            ):
                x1, z1, x2, z2 = edge
                face(
                    mix(color, (20, 28, 38), tone),
                    [(x1, z1, bottom), (x2, z2, bottom), (x2, z2, top), (x1, z1, top)],
                )
            face(
                color,
                [
                    (left, front, top),
                    (right, front, top),
                    (right, back, top),
                    (left, back, top),
                ],
            )

        # A masonry parapet outlines the actual playable roof. Adjacent lower roofs
        # remain visible beyond its edge, with condenser fins, ducts and water tanks.
        for side in (-1, 1):
            box(side * 9.0, 6, 5.3, 6.8, 2.5, (99, 102, 107), -3.6)
            for z in (7.2, 4.1):
                x = side * 8.5
                box(x, z, 2.0, 1.1, 0.6, (139, 152, 149), -1.1)
                for n in range(10):
                    line(
                        (57, 70, 72),
                        (x - 0.8 + n * 0.17, z - 0.56, -0.61),
                        (x - 0.8 + n * 0.17, z - 0.56, -0.94),
                    )
            x = side * 8.4
            for offset in (-0.36, 0.36):
                box(x + offset, 8, 0.1, 0.14, 0.8, (95, 92, 84), -1.1)
            front = [
                point(
                    x + 0.68 * math.cos(n * math.tau / 20),
                    8 + 0.68 * math.sin(n * math.tau / 20),
                    -0.35,
                )
                for n in range(20)
            ]
            upper = [
                point(
                    x + 0.68 * math.cos(n * math.tau / 20),
                    8 + 0.68 * math.sin(n * math.tau / 20),
                    0.72,
                )
                for n in range(20)
            ]
            for n in range(10, 20):
                j = (n + 1) % 20
                pygame.draw.polygon(
                    image,
                    mix((77, 60, 52), (160, 118, 87), (n - 10) / 14),
                    [upper[n], upper[j], front[j], front[n]],
                )
                pygame.draw.line(image, (87, 71, 62), upper[n], front[n])
            peak = point(x, 8, 1.04)
            for n in range(10, 20):
                pygame.draw.polygon(
                    image,
                    mix((120, 116, 105), (68, 75, 79), (n - 10) / 10),
                    [upper[n], upper[(n + 1) % 20], peak],
                )
            for height in (-0.08, 0.52):
                band = [
                    point(
                        x + 0.68 * math.cos(n * math.tau / 20),
                        8 + 0.68 * math.sin(n * math.tau / 20),
                        height,
                    )
                    for n in range(10, 21)
                ]
                pygame.draw.lines(image, (66, 65, 62), False, band, 2)

        deck = mix((117, 120, 119), SKIES[stage][2], 0.25)
        box(0, 4, 12.8, 13, 0.36, deck, -0.36)
        if self._material is None:
            for z in range(-2, 11):
                for n in range(-4, 5):
                    x1 = max(-6.4, n * 1.9 + 0.95 * (z % 2))
                    x2 = min(6.4, (n + 1) * 1.9 + 0.95 * (z % 2))
                    if x1 >= x2:
                        continue
                    tile = mix(deck, (53, 59, 66), rng.uniform(0.03, 0.18))
                    face(
                        tile,
                        [
                            (x1, z, 0),
                            (x2, z, 0),
                            (x2, min(z + 1, 10.5), 0),
                            (x1, min(z + 1, 10.5), 0),
                        ],
                    )
                    line(mix(tile, (50, 55, 63), 0.40), (x1, z, 0), (x2, z, 0))
                    line(
                        mix(tile, (55, 58, 64), 0.38),
                        (x1, z, 0),
                        (x1, min(z + 1, 10.5), 0),
                    )
                    for _ in range(12):
                        p = point(
                            rng.uniform(x1, x2), rng.uniform(z, min(z + 1, 10.5)), 0
                        )
                        image.fill(
                            mix(tile, (65, 69, 71), rng.uniform(0.08, 0.33)), (*p, 2, 1)
                        )
        # Blend grit, larger weather stains and light spilling across the roofing.
        # The mask keeps the skyline outside the material pass.
        mask = pygame.Surface(image.get_size(), depth=8)
        pygame.draw.polygon(
            mask,
            1,
            [
                point(x, z)
                for x, z in ((-6.4, -2.5), (6.4, -2.5), (6.4, 10.5), (-6.4, 10.5))
            ],
        )
        selected = pygame.surfarray.array2d(mask).astype(bool)
        if self._material is None:
            noise = np.random.default_rng(531)
            width, height = image.get_size()
            raw = noise.integers(50, 205, (36, 32), dtype=np.uint8)
            coarse = pygame.surfarray.make_surface(
                np.repeat(raw[:, :, None], 3, axis=2)
            )
            coarse = pygame.transform.smoothscale(coarse, (width, height))
            variation = (
                pygame.surfarray.array3d(coarse)[:, :, 0].astype(np.float32) - 127
            ) * 0.19
            variation += noise.normal(0, 4.0, (width, height))
            sunlight = np.clip(1 - np.arange(width)[:, None] / width * 1.2, 0, 1)
            pixels = pygame.surfarray.pixels3d(image)
            for c, warm in enumerate((24, 11, 0)):
                plane = pixels[:, :, c]
                plane[selected] = np.clip(
                    plane[selected] + (variation + warm * sunlight)[selected], 0, 255
                )
            del plane, pixels
        else:
            # Invert the ground plane's four-corner projective transform. Roof
            # material coordinates therefore stay attached to world coordinates.
            corners = ((-6.4, -2.5), (6.4, -2.5), (6.4, 10.5), (-6.4, 10.5))
            matrix, rhs = [], []
            for x, z in corners:
                u, v = point(x, z)
                matrix.extend(
                    (
                        (u, v, 1, 0, 0, 0, -u * x, -v * x),
                        (0, 0, 0, u, v, 1, -u * z, -v * z),
                    )
                )
                rhs.extend((x, z))
            a, b, c, d, e, f, g, i = np.linalg.solve(matrix, rhs)
            u, v = np.nonzero(selected)
            divisor = g * u + i * v + 1
            x = (a * u + b * v + c) / divisor
            z = (d * u + e * v + f) / divisor
            # Mirrored repeats remove border seams without distorting the grain.
            tile_width = 7.7
            last = self._material.shape[0] - 1
            tx = (np.abs(((x + 6.4) / tile_width) % 2 - 1) * last).astype(int)
            tz = (np.abs(((z + 2.5) / tile_width) % 2 - 1) * last).astype(int)
            luminance = np.clip(1 - (x + 6.4) / 12.8, 0, 1)
            ambient = (0.77 + 0.19 * luminance + 0.035 * np.clip(z / 10, 0, 1))[:, None]
            graded = self._material[tx, tz].astype(np.float32) * ambient
            graded += luminance[:, None] * (15, 6, 0)
            pixels = pygame.surfarray.pixels3d(image)
            pixels[u, v] = np.clip(graded, 0, 255)
            del pixels
        for z in (1.1, 7.0):
            for edge in (-4.6, 4.6):
                sign = 1 if edge < 0 else -1
                line((197, 183, 132), (edge, z, 0), (edge + sign * 0.86, z, 0), 2)
                line(
                    (197, 183, 132),
                    (edge, z, 0),
                    (edge, z + (0.7 if z < 3 else -0.7), 0),
                    2,
                )
        box(0, 10.45, 12.8, 0.14, 0.27, (157, 157, 151))
        for side in (-1, 1):
            box(side * 6.34, 4, 0.14, 13, 0.22, (151, 149, 143))
            for z in (8.8, 5.1, 1.3):
                box(side * 5.95, z, 0.36, 0.50, 0.04, (84, 89, 89))
                for n in range(4):
                    line(
                        (46, 52, 56),
                        (side * 5.95 - 0.12, z - 0.16 + n * 0.1, 0.05),
                        (side * 5.95 + 0.12, z - 0.16 + n * 0.1, 0.05),
                    )
        return image
