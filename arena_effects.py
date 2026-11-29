"""Rich effects for the 3D arena: spell light, character accents and atmosphere.

Every method reads the game and draws; none changes it. All motion is a function of
`game.elapsed` and object positions, so a paused frame redraws identically. The whole
module is skipped when reduced effects is on; gameplay cues live in arena_3d.
"""

from __future__ import annotations

import math

import numpy as np
import pygame

import spell_engine as base
from arena_fx import LightLayer, dome_sprite, jagged_path, mix_color, noise, scale_color

WHITE = (255, 255, 255)
# (white-hot core, body, cooling tail)
FIRE = ((255, 246, 205), (255, 172, 72), (226, 78, 34))
COUNTER = ((238, 252, 255), (118, 220, 255), (44, 118, 232))
ORB = ((255, 232, 244), (255, 110, 178), (170, 40, 150))
SHIELD = (120, 232, 255)
PERFECT_SHIELD = (255, 214, 120)
MINT = (140, 250, 222)
BOLT_GLOW, BOLT_CORE = (120, 170, 255), (255, 250, 225)
PORTAL_OPEN, PORTAL_SEALED = (200, 150, 255), (126, 240, 174)
PHASE_COLORS = {"crystal": (215, 169, 255), "mirror": (128, 235, 245), "storm": (255, 162, 104)}
EYE_COLORS = {
    "spirit": (110, 215, 204),
    "healer": (150, 255, 200),
    "archer": (255, 200, 100),
    "golem": (255, 205, 110),
    "swarm": (255, 205, 110),
}
ENEMY_SIZE = {"swarm": 0.68, "golem": 1.07}
EYE_HEIGHT = {"swarm": 0.45, "golem": 0.95}
BOLT_SECONDS = 0.3
ULTIMATE_SECONDS = 0.45
CHARGE_SECONDS = 0.85
CAST_FLASH_SECONDS = 0.3
LOW_HEALTH = 30
DUST_MOTES = 34
MAX_POOLS = 160


class ArenaEffects:
    def __init__(self, renderer):
        self.r = renderer
        self.layer = LightLayer()
        self._pools = {}
        self._static = {}
        self._cores = {}

    # --- geometry -------------------------------------------------------------------

    def at(self, position, height=0.0):
        return self.r.project(self.r.world(position, height))

    def pixels_per_unit(self, position):
        return self.r.depth_scale(self.r.world(position)[1])

    def size_at(self, position):
        """Relative on-screen size: about 1 near the wizard, smaller in the distance."""
        return self.pixels_per_unit(position) / 78

    def ground_point(self, position, radius, angle, height=0.04):
        x, z, h = self.r.world(position, height)
        return self.r.project((x + radius * math.cos(angle), z + radius * math.sin(angle), h))

    def ground_circle(self, position, radius, height=0.04, steps=40):
        return [
            self.ground_point(position, radius, index * math.tau / steps, height)
            for index in range(steps)
        ]

    # --- light on the roof, drawn before the characters -----------------------------

    def _pool(self, position, color, radius, strength=1.0):
        """Elliptical light on the ground plane, added straight to the screen."""
        x, z, _ = self.r.world(position)
        center = self.r.project((x, z, 0.02))
        half_width = int(radius * self.r.depth_scale(z)) // 4 * 4
        near, far = self.r.project((x, z - radius, 0.02)), self.r.project((x, z + radius, 0.02))
        half_height = int(abs(near[1] - far[1]) / 2) // 4 * 4
        tint = scale_color(color, max(0.0, min(1.0, strength)))
        if half_width < 4 or half_height < 4 or not any(tint):
            return
        key = (tint, half_width, half_height)
        sprite = self._pools.get(key)
        if sprite is None:
            if len(self._pools) >= MAX_POOLS:
                self._pools.clear()
            xs = np.arange(-half_width, half_width + 1) / half_width
            ys = np.arange(-half_height, half_height + 1) / half_height
            xx, yy = np.meshgrid(xs, ys, indexing="ij")
            falloff = np.clip(1 - np.sqrt(xx * xx + yy * yy), 0, 1) ** 2
            pixels = (falloff[:, :, None] * np.array(tint, dtype=np.float32)).astype(np.uint8)
            sprite = self._pools[key] = pygame.surfarray.make_surface(pixels)
        self.r.screen.blit(
            sprite,
            (center[0] - half_width, center[1] - half_height),
            special_flags=pygame.BLEND_RGB_ADD,
        )

    def _sunlight(self, stage):
        """Warm low sun from the upper left; one cached image per arena size and stage."""
        size = self.r.rect.size
        key = ("sun", size, stage)
        if key not in self._static:
            width, height = size
            xx, yy = np.meshgrid(np.arange(width), np.arange(height), indexing="ij")
            distance = np.sqrt((xx - 0.16 * width) ** 2 + (yy + 0.08 * height) ** 2) / (1.05 * width)
            falloff = np.clip(1 - distance, 0, 1) ** 2.4
            warmth = ((62, 38, 16), (30, 34, 52), (56, 44, 22), (64, 30, 22), (26, 26, 52))[stage % 5]
            pixels = (falloff[:, :, None] * np.array(warmth, dtype=np.float32)).astype(np.uint8)
            self._static[key] = pygame.surfarray.make_surface(pixels)
        return self._static[key]

    def draw_ground_light(self, game):
        screen, rect, t = self.r.screen, self.r.rect, game.elapsed
        screen.blit(
            self._sunlight(int(getattr(game, "stage", 0))),
            rect.topleft,
            special_flags=pygame.BLEND_RGB_ADD,
        )
        self._pool(game.player, (60, 150, 135), 1.0, 0.35)
        for enemy in game.enemies:
            kind = getattr(enemy, "kind", "spirit")
            if kind == "boss_crystal":
                self._pool(enemy.position, PHASE_COLORS["crystal"], 0.9, 0.5)
            else:
                self._pool(
                    enemy.position, EYE_COLORS.get(kind, EYE_COLORS["spirit"]),
                    0.6 * ENEMY_SIZE.get(kind, 1), 0.28,
                )
        if game.boss:
            color = PHASE_COLORS.get(getattr(game, "boss_phase", ""), PHASE_COLORS["crystal"])
            self._pool(game.boss.position, color, 2.0, 0.42 + 0.1 * math.sin(t * 2.6))
        for portal in getattr(game, "portals", []):
            self._pool(
                portal.position, PORTAL_SEALED if portal.progress >= 1 else PORTAL_OPEN, 1.0, 0.45
            )
        for drop in getattr(game, "mana_drops", []):
            self._pool(drop.position, MINT, 0.4, 0.4)
        for shot in game.projectiles[-64:]:
            palette = COUNTER if getattr(shot, "kind", "") == "Counter" else FIRE
            self._pool(shot.position, palette[1], 1.3 if shot.splash else 0.9, 0.55)
        for orb in getattr(game, "hostile_orbs", [])[-96:]:
            self._pool(orb.position, ORB[1], 0.6, 0.45)
        if t < game.shield_until:
            perfect = t < getattr(game, "perfect_until", 0)
            self._pool(game.player, PERFECT_SHIELD if perfect else SHIELD, 1.3, 0.45)
        if game.flash > 0:
            progress = 1 - min(1.0, game.flash / ULTIMATE_SECONDS)
            self._pool(game.player, base.COLORS["Ultimate"], 2 + 5 * progress, 1 - progress)

    # --- light layer, drawn after the characters -------------------------------------

    def draw(self, game):
        self._portal_cores(game)
        self.layer.begin(self.r.rect)
        self._dust(game)
        self._enemy_lights(game)
        self._boss_lights(game)
        self._scenery_lights(game)
        self._staff(game)
        self._shots(game)
        self._orbs(game)
        self._bolts(game)
        self._particles(game)
        self._shockwaves(game)
        self._portal_lights(game)
        self._telegraphs(game)
        self._runes(game)
        self._shield_lights(game)
        self._ultimate(game)
        self._tether(game)
        self.layer.finish(self.r.screen)
        self._domes(game)
        self._health_pips(game)
        self._safe_lane(game)

    def _dust(self, game):
        rect, t = self.r.rect, game.elapsed
        for index in range(DUST_MOTES):
            x = (noise(index, 1) * rect.width + t * (5 + 9 * noise(index, 2))) % rect.width
            y = (noise(index, 3) * rect.height - t * (3 + 6 * noise(index, 4))) % rect.height
            twinkle = 0.3 + 0.7 * abs(math.sin(t * (0.7 + noise(index, 5)) + index))
            self.layer.circle(
                (rect.x + x, rect.y + y),
                scale_color((255, 214, 160), 0.42 * twinkle),
                1 if index % 3 else 2,
            )

    def _enemy_lights(self, game):
        t = game.elapsed
        for enemy in game.enemies:
            kind = getattr(enemy, "kind", "spirit")
            scale = self.size_at(enemy.position)
            if kind == "boss_crystal":
                pulse = 0.75 + 0.25 * math.sin(t * 3 + enemy.x)
                self.layer.glow(self.at(enemy.position, 0.6), PHASE_COLORS["crystal"], 36 * scale, pulse)
                continue
            size = ENEMY_SIZE.get(kind, 1)
            eyes = self.at(enemy.position, EYE_HEIGHT.get(kind, 0.70) * size)
            self.layer.glow(eyes, EYE_COLORS.get(kind, EYE_COLORS["spirit"]), 15 * scale * size, 0.85)
            if enemy.charge > 0:
                charged = 1 - min(1.0, enemy.charge / CHARGE_SECONDS)
                self.layer.glow(self.at(enemy.position, 0.5), (255, 205, 110), (16 + 26 * charged) * scale)
            if kind == "golem" and t < getattr(enemy, "exposed_until", 0):
                self.layer.glow(self.at(enemy.position, 0.55), (255, 170, 70), 28 * scale, 0.9)
            if t < getattr(enemy, "hit_until", 0):
                self.layer.glow(self.at(enemy.position, 0.5 * size), WHITE, 32 * scale * size)
            if enemy is getattr(game, "marked", None):
                ring = self.ground_circle(enemy.position, 0.5 * size, steps=20)
                self.layer.lines(ring, (255, 120, 120), 2, closed=True)

    def _boss_lights(self, game):
        boss, t = game.boss, game.elapsed
        if not boss:
            return
        phase = getattr(game, "boss_phase", "crystal")
        color = PHASE_COLORS.get(phase, PHASE_COLORS["crystal"])
        scale = self.size_at(boss.position)
        core = self.at(boss.position, 0.8)
        self.layer.glow(core, color, 46 * scale, 0.42 + 0.14 * math.sin(t * 2.6))
        if boss.charge > 0:
            charged = 1 - min(1.0, boss.charge / CHARGE_SECONDS)
            self.layer.glow(core, (255, 225, 170), (14 + 34 * charged) * scale, 0.8)
        if t < getattr(boss, "hit_until", 0):
            self.layer.glow(core, WHITE, 72 * scale)
        if self._boss_shielded(game):
            center, radius = self._boss_dome(game)
            self.layer.ellipse(center, radius, radius, color, 2)
            for index in range(3):
                squash = abs(math.cos(t * 1.3 + index * 1.05))
                self.layer.ellipse(center, radius * squash, radius, scale_color(color, 0.4), 1)
        elif phase in ("crystal", "mirror"):
            for index in range(7):  # stunned: sparks crackle around the open guardian
                flicker = noise(index, round(t * 18))
                angle = index * math.tau / 7 + flicker * 2
                spark = (core[0] + math.cos(angle) * 58 * scale, core[1] + math.sin(angle) * 44 * scale)
                self.layer.glow(spark, (255, 236, 160), 12 * scale, 0.4 + 0.6 * flicker)
        else:
            for index in range(5):  # storm: embers orbit the guardian
                angle = t * 2.0 + index * math.tau / 5
                ember = self.ground_point(boss.position, 1.15, angle, 1.0 + 0.25 * math.sin(t * 3 + index))
                self.layer.glow(ember, color, 14 * scale, 0.9)
                self.layer.circle(ember, (255, 240, 220), 2)

    def _scenery_lights(self, game):
        t = game.elapsed
        if getattr(game, "stage", -1) == 2 and getattr(game, "mode", "") == "adventure":
            health = max(0.0, min(1.0, game.tree_health / 100))
            color = mix_color((255, 110, 96), (96, 226, 150), health)
            self.layer.glow(self.at((435, 440), 1.3), color, 84, 0.3 + 0.2 * health)
            ring = self.ground_circle((435, 440), 0.95 + 0.06 * math.sin(t * 2.2))
            self.layer.lines(ring, scale_color(color, 0.7), 2, closed=True)
        for drop in getattr(game, "mana_drops", []):
            self.layer.glow(self.at(drop.position, 0.2), MINT, 13 * self.size_at(drop.position), 0.8)
        if getattr(game, "cursor_live", False) and getattr(game, "cursor", None) is not None:
            self.layer.glow(self.at(game.cursor, 0.06), (248, 244, 195), 18, 0.6)

    def _staff(self, game):
        tip = self.r._staff_tip
        if not tip:
            return
        point, t = self.r.project(tip), game.elapsed
        self.layer.glow(point, (103, 250, 220), 16 + 3 * math.sin(t * 4), 0.7)
        self.layer.circle(point, (220, 255, 245), 2)
        spell, cast_at = max(game.last_cast.items(), key=lambda item: item[1])
        age = t - cast_at
        if not 0 <= age < CAST_FLASH_SECONDS:
            return
        fresh = 1 - age / CAST_FLASH_SECONDS
        color = base.COLORS[spell]
        self.layer.glow(point, color, 30 + 46 * fresh, fresh)
        for index in range(6):
            angle = index * math.tau / 6 + age * 6
            inner, outer = 8 + 30 * (1 - fresh), 26 + 30 * (1 - fresh)
            self.layer.line(
                (point[0] + math.cos(angle) * inner, point[1] + math.sin(angle) * inner),
                (point[0] + math.cos(angle) * outer, point[1] + math.sin(angle) * outer),
                scale_color(color, 0.5 + 0.5 * fresh),
                2,
            )

    def _shots(self, game):
        for shot in game.projectiles[-64:]:
            core, body, tail = COUNTER if getattr(shot, "kind", "") == "Counter" else FIRE
            size = self.size_at(shot.position) * (1.5 if shot.splash else 1.0)
            heading = (
                shot.velocity.normalize() if shot.velocity.length_squared() else pygame.Vector2(0, -1)
            )
            side = pygame.Vector2(-heading.y, heading.x)
            for step in range(7, 0, -1):
                cooled = step / 7
                self.layer.glow(
                    self.at(shot.position - heading * (step * 8.5), 0.32),
                    mix_color(body, tail, cooled),
                    (23 - 13 * cooled) * size,
                    1 - 0.7 * cooled,
                )
            head = self.at(shot.position, 0.32)
            self.layer.glow(head, body, 30 * size)
            self.layer.circle(head, core, max(2, round(5 * size)))
            flicker = round(shot.position.y / 6)
            for index in range(3):  # embers shed behind the fireball
                drift = noise(index, round(shot.position.x), flicker)
                ember = (
                    shot.position
                    - heading * (14 + 46 * drift)
                    + side * ((noise(index, 7, flicker) - 0.5) * 20)
                )
                self.layer.circle(self.at(ember, 0.32 + 0.12 * drift), body, 1 if drift > 0.5 else 2)

    def _orbs(self, game):
        for orb in getattr(game, "hostile_orbs", [])[-96:]:
            size = self.size_at(orb.position)
            heading = (
                orb.velocity.normalize() if orb.velocity.length_squared() else pygame.Vector2(0, 1)
            )
            for step in range(4, 0, -1):
                self.layer.glow(
                    self.at(orb.position - heading * (step * 7), 0.32),
                    mix_color(ORB[1], ORB[2], step / 4),
                    (17 - 2.5 * step) * size,
                    1 - 0.2 * step,
                )
            head = self.at(orb.position, 0.32)
            self.layer.glow(head, ORB[1], 22 * size)
            self.layer.circle(head, ORB[0], max(2, round(4 * size)))

    def _bolts(self, game):
        for index, (points, life) in enumerate(game.bolts):
            if len(points) < 2:
                continue
            fade = max(0.0, min(1.0, life / BOLT_SECONDS))
            frame = round(life * 60)  # a new shape every frame makes the bolt flicker
            nodes = [self.at(point, 0.45) for point in points]
            if self.r._staff_tip and points[0].distance_to(game.player) < 1:
                nodes[0] = self.r.project(self.r._staff_tip)
            for segment in range(len(nodes) - 1):
                start, end = nodes[segment], nodes[segment + 1]
                seed = index * 31 + segment * 7 + frame * 0.37
                path = jagged_path(start, end, seed, sway=0.14)
                self.layer.lines(path, scale_color(BOLT_GLOW, 0.85 * fade), 6)
                self.layer.lines(path, scale_color(BOLT_CORE, 0.55 + 0.45 * fade), 2)
                along = pygame.Vector2(end) - pygame.Vector2(start)
                if along.length_squared() > 1:
                    for fork in range(2):
                        anchor = pygame.Vector2(path[1 + int(noise(seed, fork) * (len(path) - 2))])
                        turn = (25 + 30 * noise(seed, fork, 2)) * (1 if fork else -1)
                        reach = 28 + 46 * noise(seed, fork, 3)
                        tip = anchor + along.normalize().rotate(turn) * reach
                        self.layer.lines(
                            jagged_path(anchor, tip, seed + fork + 1, sway=0.2),
                            scale_color((150, 185, 255), 0.8 * fade),
                            1,
                        )
                self.layer.glow(end, (160, 195, 255), 8 + 26 * fade, 0.7 * fade)
            self.layer.glow(nodes[0], (160, 195, 255), 22, 0.7 * fade)

    def _particles(self, game):
        for particle in game.particles[-300:]:
            if particle.life <= 0:
                continue
            left = particle.life / particle.total_life
            height = 0.25 + 0.3 * (1 - left)  # sparks lift as they cool
            self.layer.line(
                self.at(particle.position - particle.velocity * 0.035, height),
                self.at(particle.position, height),
                scale_color(particle.color, 0.2 + 0.55 * left),
                max(1, round(particle.size * left * 0.5)),
            )

    def _shockwaves(self, game):
        for position, radius, life, color in game.rings:
            reach = min(8, radius / 85)
            fade = max(0.0, min(1.0, life * 2.2))
            self.layer.lines(
                self.ground_circle(position, reach), scale_color(color, 0.8 * fade), round(2 + 4 * fade), True
            )
            if reach > 0.5:
                echo = self.ground_circle(position, reach * 0.8)
                self.layer.lines(echo, scale_color(color, fade * 0.45), 2, True)

    def _portal_shape(self, portal):
        center = self.at(portal.position, 0.62)
        radius = 0.5 * self.pixels_per_unit(portal.position)
        return center, radius * 0.82, radius

    def _portal_cores(self, game):
        """Dark discs under the portal light give the gateways depth."""
        for portal in getattr(game, "portals", []):
            center, radius_x, radius_y = self._portal_shape(portal)
            sealed = portal.progress >= 1
            key = (int(radius_x), int(radius_y), sealed)
            if key not in self._cores:
                core = pygame.Surface((key[0] * 2, key[1] * 2), pygame.SRCALPHA)
                pygame.draw.ellipse(
                    core, (20, 64, 44, 110) if sealed else (20, 10, 40, 185), core.get_rect()
                )
                self._cores[key] = core
            self.r.screen.blit(self._cores[key], (center[0] - key[0], center[1] - key[1]))

    def _portal_lights(self, game):
        t = game.elapsed
        for portal in getattr(game, "portals", []):
            center, radius_x, radius_y = self._portal_shape(portal)
            if portal.progress >= 1:
                self.layer.ellipse(center, radius_x, radius_y, PORTAL_SEALED, 3)
                self.layer.glow(center, (90, 220, 150), radius_y * 1.2, 0.5)
                continue
            self.layer.ellipse(center, radius_x, radius_y, PORTAL_OPEN, 3)
            self.layer.glow(center, (150, 90, 230), radius_y * 1.5, 0.55)
            for index in range(3):
                shrink = 0.82 - 0.2 * index
                start = -t * 2.4 + index * 2.09
                self.layer.arc(
                    center, radius_x * shrink, radius_y * shrink,
                    mix_color(PORTAL_OPEN, WHITE, 0.25 * index), start, start + 1.5, 2,
                )
            for index in range(6):  # sparks spiral into the gateway
                inward = (t * 0.55 + index / 6) % 1
                angle = t * 3.1 + index * 1.9
                spark = (
                    center[0] + math.cos(angle) * radius_x * (1 - inward),
                    center[1] + math.sin(angle) * radius_y * (1 - inward),
                )
                self.layer.circle(spark, scale_color(PORTAL_OPEN, 0.5 + 0.5 * inward), 2)
            if portal.progress > 0:  # sealing progress runs clockwise from the top
                top = math.pi / 2
                self.layer.arc(
                    center, radius_x + 6, radius_y + 6, PORTAL_SEALED,
                    top - portal.progress * math.tau, top, 4,
                )

    def _telegraphs(self, game):
        t = game.elapsed
        for source in list(game.enemies) + ([game.boss] if game.boss else []):
            if source.charge <= 0 or source.aim is None:
                continue
            start = pygame.Vector2(self.at(source.position, 0.45))
            end = pygame.Vector2(self.at(source.position + source.aim * 420, 0.25))
            urgency = 1 - min(1.0, source.charge / CHARGE_SECONDS)
            color = scale_color(mix_color((255, 205, 110), (255, 96, 84), urgency), 0.6 + 0.4 * urgency)
            dashes, shift = 16, (t * 3) % 1
            for dash in range(dashes):
                begin = (dash + shift) / dashes
                if begin < 1:
                    stop = min(1.0, begin + 0.5 / dashes)
                    self.layer.line(start.lerp(end, begin), start.lerp(end, stop), color, 3 if urgency > 0.6 else 2)

    def _runes(self, game):
        t = game.elapsed
        for position, until in getattr(game, "runes", []):
            fade = max(0.0, min(1.0, (until - t) / 0.5))
            color = scale_color(MINT, fade)
            self.layer.lines(self.ground_circle(position, 0.85), color, 3, True)
            star = [self.ground_point(position, 0.62, t * 0.8 + index * math.tau / 6) for index in range(6)]
            self.layer.lines(star[0::2], color, 2, True)
            self.layer.lines(star[1::2], color, 2, True)
            self.layer.glow(self.at(position, 0.05), MINT, 44 * self.size_at(position), 0.4 * fade)

    def _shield_shape(self, game):
        age = game.elapsed - game.last_cast["Shield"]
        pop = 1 + 0.22 * max(0.0, 1 - age / 0.16) if age >= 0 else 1.0  # snaps open, then settles
        radius = 0.86 * pop
        return self.at(game.player, 0.78), radius * self.pixels_per_unit(game.player), radius

    def _shield_fade(self, game):
        return max(0.0, min(1.0, (game.shield_until - game.elapsed) / 0.3))

    def _shield_lights(self, game):
        t = game.elapsed
        if t >= game.shield_until:
            return
        color = PERFECT_SHIELD if t < getattr(game, "perfect_until", 0) else SHIELD
        fade = self._shield_fade(game)
        center, radius, world_radius = self._shield_shape(game)
        self.layer.ellipse(center, radius, radius, scale_color(color, fade), 3)
        for index in range(3):
            squash = abs(math.cos(t * 1.7 + index * 1.05))
            self.layer.ellipse(center, radius * squash, radius, scale_color(color, 0.35 * fade), 1)
        ground = self.ground_circle(game.player, world_radius, height=0.03)
        self.layer.lines(ground, scale_color(color, 0.8 * fade), 3, True)
        for index in range(5):
            angle = t * 2.2 + index * 1.257
            glint = (
                center[0] + math.cos(angle) * radius * 0.92,
                center[1] + math.sin(angle * 1.3 + index) * radius * 0.55,
            )
            self.layer.circle(glint, scale_color(WHITE, 0.8 * fade), 1)

    def _ultimate(self, game):
        if game.flash <= 0:
            return
        progress = 1 - min(1.0, game.flash / ULTIMATE_SECONDS)
        fade = 1 - progress
        bright = mix_color(base.COLORS["Ultimate"], WHITE, 0.3)
        x, z, _ = self.r.world(game.player)
        for index in range(20):
            angle = index * math.tau / 20 + noise(index, 9) * 0.2
            inner = 0.5 + 2.5 * progress
            outer = inner + 1.2 + 5.5 * progress * noise(index, 3)
            self.layer.line(
                self.r.project((x + math.cos(angle) * inner, z + math.sin(angle) * inner, 0.05)),
                self.r.project((x + math.cos(angle) * outer, z + math.sin(angle) * outer, 0.05)),
                scale_color(bright, fade),
                3,
            )
        for step in range(9):  # pillar of light over the wizard
            self.layer.glow(self.at(game.player, step * 0.55), bright, (54 - 3 * step) * (0.6 + 0.4 * fade), fade)
        wave = self.ground_circle(game.player, 0.8 + 8.5 * progress)
        self.layer.lines(wave, scale_color(bright, fade), round(3 + 7 * fade), True)

    def _tether(self, game):
        held = getattr(game, "held_object", None)
        if held is None or not self.r._staff_tip:
            return
        start, end = self.r.project(self.r._staff_tip), self.at(held.position, 0.55)
        path = jagged_path(start, end, round(game.elapsed * 24), sway=0.05)
        self.layer.lines(path, (60, 200, 165), 5)
        self.layer.lines(path, (200, 255, 240), 2)
        self.layer.glow(end, base.COLORS["Telekinesis"], 34 * self.size_at(held.position), 0.8)

    # --- translucent overlays and readouts --------------------------------------------

    def _boss_shielded(self, game):
        phase = getattr(game, "boss_phase", "")
        return phase in ("crystal", "mirror") and game.elapsed >= getattr(game, "boss_exposed_until", 0)

    def _boss_dome(self, game):
        return self.at(game.boss.position, 0.95), 1.05 * self.pixels_per_unit(game.boss.position)

    def _blit_dome(self, color, center, radius, opacity):
        sprite = dome_sprite(color, int(radius) // 2 * 2)
        sprite.set_alpha(int(255 * max(0.0, min(1.0, opacity))))
        self.r.screen.blit(sprite, sprite.get_rect(center=(round(center[0]), round(center[1]))))

    def _domes(self, game):
        t = game.elapsed
        if t < game.shield_until:
            color = PERFECT_SHIELD if t < getattr(game, "perfect_until", 0) else SHIELD
            center, radius, _ = self._shield_shape(game)
            self._blit_dome(color, center, radius, 0.8 * self._shield_fade(game))
        if game.boss and self._boss_shielded(game):
            center, radius = self._boss_dome(game)
            self._blit_dome(PHASE_COLORS[game.boss_phase], center, radius, 0.85)

    def _health_pips(self, game):
        """Remaining hits for tougher enemies, drawn above their heads."""
        screen = self.r.screen
        for enemy in game.enemies:
            total = int(getattr(enemy, "max_hp", 1))
            kind = getattr(enemy, "kind", "spirit")
            if total <= 1 or kind == "boss_crystal":
                continue
            scale = self.size_at(enemy.position)
            width, gap = max(7, round(11 * scale)), max(2, round(3 * scale))
            top = self.at(enemy.position, (1.45 if kind == "golem" else 1.25) * ENEMY_SIZE.get(kind, 1))
            left = top[0] - (total * (width + gap) - gap) / 2
            for index in range(total):
                pip = pygame.Rect(round(left + index * (width + gap)), round(top[1]), width, max(3, width // 2))
                filled = index < getattr(enemy, "hp", total)
                pygame.draw.rect(screen, (255, 122, 116) if filled else (40, 44, 54), pip, border_radius=2)
                pygame.draw.rect(screen, (18, 20, 28), pip, 1, border_radius=2)

    def _safe_lane(self, game):
        """During the guardian's storm, tint the deadly roof red and the safe lane green."""
        safe = getattr(game, "safe_x", None)
        if safe is None:
            return
        rect = self.r.rect
        remaining = max(0.0, getattr(game, "storm_strike_at", 0) - game.elapsed)
        urgency = 1 - min(1.0, remaining / 2.0)
        veil = pygame.Surface(rect.size, pygame.SRCALPHA)

        def quad(left, right, color):
            corners = [self.at(point, 0.04) for point in ((left, 450), (right, 450), (right, 600), (left, 600))]
            pygame.draw.polygon(veil, color, [(x - rect.x, y - rect.y) for x, y in corners])

        danger = (255, 70, 60, int(34 + 60 * urgency * (0.6 + 0.4 * math.sin(game.elapsed * 12))))
        quad(40, safe - 80, danger)
        quad(safe + 80, 830, danger)
        quad(safe - 80, safe + 80, (120, 255, 170, 52))
        self.r.screen.blit(veil, rect.topleft)

    # --- finishing pass -------------------------------------------------------------------

    def _edge_shade(self, color):
        size = self.r.rect.size
        key = ("edge", size, color)
        if key not in self._static:
            width, height = size
            xs = (np.arange(width) - width / 2) / (width / 2)
            ys = (np.arange(height) - height / 2) / (height / 2)
            xx, yy = np.meshgrid(xs, ys, indexing="ij")
            strength = np.clip((np.sqrt(xx * xx + yy * yy) - 0.62) / 0.6, 0, 1) ** 1.5
            shade = pygame.Surface(size, pygame.SRCALPHA)
            shade.fill((*color, 0))
            alphas = pygame.surfarray.pixels_alpha(shade)
            alphas[:, :] = (strength * 118).astype(np.uint8)
            del alphas
            self._static[key] = shade
        return self._static[key]

    def draw_atmosphere(self, game):
        screen, rect = self.r.screen, self.r.rect
        vignette = self._edge_shade((8, 10, 18))
        screen.blit(vignette, rect.topleft)
        if game.state == "playing" and 0 < game.health <= LOW_HEALTH:
            warning = self._edge_shade((214, 34, 44))
            warning.set_alpha(int(255 * (0.55 + 0.35 * math.sin(game.elapsed * 5.5))))
            screen.blit(warning, rect.topleft)
