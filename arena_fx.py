"""Light layer with bloom, plus small deterministic helpers for arena effects.

Bright shapes are drawn on a black surface with ordinary Pygame calls. `finish()` adds
that surface to the screen three times: two blurred copies for the halo and the sharp
original for the core. Nothing here reads the wall clock or a random generator, so the
same game state always produces the same pixels (a paused frame never shimmers).
"""

from __future__ import annotations

import math

import numpy as np
import pygame

MAX_CACHED_SPRITES = 160
MAX_SWAY_SPAN = 240  # px; long bolts do not wander further than short ones
BLOOM_TIGHT = (115, 115, 115)  # brightness of the 1/4-resolution halo
BLOOM_WIDE = (165, 165, 165)  # brightness of the 1/8-resolution halo
STRENGTH_STEPS = 8

_dome_cache: dict = {}


def noise(*values):
    """Repeatable pseudo-random number in [0, 1) derived only from the arguments."""
    seed = 0.0
    for index, value in enumerate(values):
        seed += float(value) * (12.9898 + 78.233 * index)
    return (math.sin(seed) * 43758.5453) % 1.0


def scale_color(color, amount):
    return tuple(max(0, min(255, int(channel * amount))) for channel in color[:3])


def mix_color(first, second, amount):
    return tuple(round(a + (b - a) * amount) for a, b in zip(first[:3], second[:3]))


def jagged_path(start, end, seed, sway=0.16):
    """Lightning-style polyline from start to end; both endpoints stay exact."""
    start, end = pygame.Vector2(start), pygame.Vector2(end)
    span = end - start
    length = span.length()
    if length < 1:
        return [tuple(start), tuple(end)]
    pieces = max(3, int(length / 26))
    normal = pygame.Vector2(-span.y, span.x) / length
    reach = sway * min(length, MAX_SWAY_SPAN)
    points = [tuple(start)]
    for index in range(1, pieces):
        along = index / pieces
        # The envelope pins both ends so chained bolts meet exactly.
        offset = (noise(seed, index) - 0.5) * 2 * reach * math.sin(along * math.pi)
        point = start + span * along + normal * offset
        points.append((point.x, point.y))
    points.append(tuple(end))
    return points


def dome_sprite(color, radius):
    """Translucent energy sphere: faint centre, bright rim and a soft highlight."""
    radius = max(4, int(radius))
    key = (tuple(color[:3]), radius)
    if key in _dome_cache:
        return _dome_cache[key]
    if len(_dome_cache) >= MAX_CACHED_SPRITES:
        _dome_cache.clear()
    size = radius * 2 + 1
    axis = (np.arange(size) - radius) / radius
    xx, yy = np.meshgrid(axis, axis, indexing="ij")
    distance = np.sqrt(xx * xx + yy * yy)
    inside = distance <= 1.0
    alpha = 20 + 150 * distance**5 + 70 * np.clip((distance - 0.9) / 0.1, 0, 1)
    highlight = np.exp(-(((xx + 0.38) ** 2 + (yy + 0.42) ** 2) / 0.05))
    alpha = np.where(inside, np.clip(alpha + 90 * highlight, 0, 235), 0)
    sprite = pygame.Surface((size, size), pygame.SRCALPHA)
    pixels = pygame.surfarray.pixels3d(sprite)
    for channel in range(3):
        pixels[:, :, channel] = np.clip(color[channel] + (255 - color[channel]) * highlight, 0, 255)
    del pixels
    alphas = pygame.surfarray.pixels_alpha(sprite)
    alphas[:, :] = alpha.astype(np.uint8)
    del alphas
    _dome_cache[key] = sprite
    return sprite


class LightLayer:
    """Additive light buffer for one arena frame. Coordinates are screen pixels."""

    def __init__(self):
        self.surface = None
        self.origin = (0, 0)
        self.dirty = False
        self._sprites = {}

    def begin(self, rect):
        rect = pygame.Rect(rect)
        if self.surface is None or self.surface.get_size() != rect.size:
            self.surface = pygame.Surface(rect.size)
        self.surface.fill((0, 0, 0))
        self.origin = rect.topleft
        self.dirty = False

    def _local(self, point):
        return point[0] - self.origin[0], point[1] - self.origin[1]

    def _sprite(self, color, radius):
        key = (color, radius)
        sprite = self._sprites.get(key)
        if sprite is None:
            if len(self._sprites) >= MAX_CACHED_SPRITES:
                self._sprites.clear()
            axis = np.arange(-radius, radius + 1) / radius
            xx, yy = np.meshgrid(axis, axis, indexing="ij")
            falloff = np.clip(1 - np.sqrt(xx * xx + yy * yy), 0, 1) ** 2.2
            pixels = (falloff[:, :, None] * np.array(color, dtype=np.float32)).astype(np.uint8)
            sprite = pygame.surfarray.make_surface(pixels)
            self._sprites[key] = sprite
        return sprite

    def glow(self, point, color, radius, strength=1.0):
        """Soft radial light. Overlapping glows add up."""
        radius = int(radius) // 2 * 2
        steps = round(max(0.0, min(1.0, strength)) * STRENGTH_STEPS)
        if radius < 2 or steps <= 0:
            return
        sprite = self._sprite(scale_color(color, steps / STRENGTH_STEPS), radius)
        x, y = self._local(point)
        self.surface.blit(sprite, (x - radius, y - radius), special_flags=pygame.BLEND_RGB_ADD)
        self.dirty = True

    def circle(self, point, color, radius, width=0):
        pygame.draw.circle(self.surface, color, self._local(point), max(1, radius), width)
        self.dirty = True

    def line(self, start, end, color, width=1):
        pygame.draw.line(self.surface, color, self._local(start), self._local(end), max(1, width))
        self.dirty = True

    def lines(self, points, color, width=1, closed=False):
        if len(points) < 2:
            return
        local = [self._local(point) for point in points]
        pygame.draw.lines(self.surface, color, closed, local, max(1, width))
        self.dirty = True

    def polygon(self, points, color):
        if len(points) < 3:
            return
        pygame.draw.polygon(self.surface, color, [self._local(point) for point in points])
        self.dirty = True

    def ellipse(self, center, radius_x, radius_y, color, width=1):
        if radius_x < 2 or radius_y < 2:
            return
        x, y = self._local(center)
        box = pygame.Rect(0, 0, int(radius_x * 2), int(radius_y * 2))
        box.center = (round(x), round(y))
        pygame.draw.ellipse(self.surface, color, box, max(1, width))
        self.dirty = True

    def arc(self, center, radius_x, radius_y, color, start_angle, stop_angle, width=2):
        if radius_x < 2 or radius_y < 2:
            return
        x, y = self._local(center)
        box = pygame.Rect(0, 0, int(radius_x * 2), int(radius_y * 2))
        box.center = (round(x), round(y))
        pygame.draw.arc(self.surface, color, box, start_angle, stop_angle, max(1, width))
        self.dirty = True

    def finish(self, screen):
        """Add the halo and then the sharp shapes to the screen at the arena origin."""
        if not self.dirty:
            return
        width, height = self.surface.get_size()
        quarter = pygame.transform.smoothscale(
            self.surface, (max(1, width // 4), max(1, height // 4))
        )
        eighth = pygame.transform.smoothscale(quarter, (max(1, width // 8), max(1, height // 8)))
        quarter.fill(BLOOM_TIGHT, special_flags=pygame.BLEND_RGB_MULT)
        eighth.fill(BLOOM_WIDE, special_flags=pygame.BLEND_RGB_MULT)
        for halo in (eighth, quarter):
            screen.blit(
                pygame.transform.smoothscale(halo, (width, height)),
                self.origin,
                special_flags=pygame.BLEND_RGB_ADD,
            )
        screen.blit(self.surface, self.origin, special_flags=pygame.BLEND_RGB_ADD)
