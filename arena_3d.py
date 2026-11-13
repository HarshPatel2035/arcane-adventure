"""Perspective-projected rooftop with 3D props and depth-sorted character artwork.

Simulation remains in its original 2D coordinates. Rendering uses actual 3D vertices,
a fixed perspective camera, face lighting and a painter's depth sort. This is a
software renderer, not a GPU engine; keeping simulation unchanged preserves controls.
"""

from __future__ import annotations
import math
from pathlib import Path
import pygame

from urban_actors import draw_guardian, draw_hostile, draw_mage
from urban_scene import UrbanRooftopScene


class Arena3DRenderer:
    def __init__(self, screen):
        self.screen = screen
        self.rect = pygame.Rect(0, 86, 870, 514)
        self.faces = []
        self.font = pygame.font.SysFont("Arial", 12, bold=True)
        self.last_face_count = 0
        self.reduced_effects = False
        self._camera_offset = (0, 0)
        self._glows = {}
        self.scene = UrbanRooftopScene()
        self._shadow_stamps = {}
        self._light_direction = pygame.Vector3(-0.65, 0.35, 0.67).normalize()
        hero_path = Path(__file__).resolve().parent / "assets/images/rooftop_mage.png"
        self.hero_image = pygame.image.load(str(hero_path)) if hero_path.is_file() else None
        self.hero_sizes = {}
        self._staff_tip = None

    @staticmethod
    def world(position, height=0):
        return ((float(position[0]) - 435) / 80, (600 - float(position[1])) / 85, height)

    def project(self, point):
        x, z, height = point
        scale = 78 / max(0.7, 1 + z / 8)
        return (
            self.rect.centerx + x * scale + self._camera_offset[0],
            self.rect.bottom - 18 - z * scale * 0.95 - height * scale + self._camera_offset[1],
        )

    def glow(self, point, color, radius=20):
        if self.reduced_effects:
            return
        key = (color, radius)
        if key not in self._glows:
            surface = pygame.Surface((radius * 2 + 2, radius * 2 + 2))
            for r in range(radius, 0, -2):
                strength = (1 - r / radius) ** 2 * 0.30
                pygame.draw.circle(
                    surface, tuple(int(c * strength) for c in color), (radius + 1, radius + 1), r
                )
            self._glows[key] = surface
        surface = self._glows[key]
        self.screen.blit(
            surface,
            (point[0] - radius - 1, point[1] - radius - 1),
            special_flags=pygame.BLEND_RGB_ADD,
        )

    def shadow(self, pos, radius):
        # Bake translucent penumbra into a small stamp so pavement detail shows through.
        foot = self.project(pos)
        edge = self.project((pos[0] + radius, pos[1], pos[2]))
        size = max(2, round(edge[0] - foot[0]))
        if size not in self._shadow_stamps:
            stamp = pygame.Surface((size * 4, size * 2), pygame.SRCALPHA)
            for i in range(8):
                inset = i * size / 16
                box = pygame.Rect(inset, size * 0.25 + inset / 2,
                                  size * 3.7 - 2 * inset, size * 1.15 - inset)
                pygame.draw.ellipse(stamp, (16, 20, 30, 8 + 6 * i), box)
            for i in range(5):
                pygame.draw.ellipse(stamp, (12, 14, 20, 60 + i * 12),
                                    (size * (0.25 + i * 0.09), size * (0.71 + i * 0.04),
                                     size * (1.5 - i * 0.18), size * (0.58 - i * 0.07)))
            self._shadow_stamps[size] = stamp
        self.screen.blit(self._shadow_stamps[size], (foot[0] - size, foot[1] - size))

    def polygon(self, vertices, color, luminous=False):
        if len(vertices) < 3:
            return
        # All primitives are deliberately small and entirely in front of the camera.
        a, b, c = map(pygame.Vector3, vertices[:3])
        normal = (b - a).cross(c - a)
        shaded = color[:3]
        if not luminous and normal.length_squared():
            incidence = max(0.0, normal.normalize().dot(self._light_direction))
            # Warm direct sunlight over cool light reflected from the sky.
            shaded = tuple(min(255, int(channel * (ambient + sun * incidence)))
                           for channel, ambient, sun in zip(color[:3],
                                                           (0.60, 0.65, 0.73),
                                                           (0.59, 0.44, 0.26)))
        depth = sum(v[1] - 0.03 * v[2] for v in vertices) / len(vertices)
        self.faces.append((depth, [self.project(v) for v in vertices], shaded))

    def prism(self, pos, radius, height, color, sides=6, top_radius=None):
        x, z, h = pos
        top_radius = radius if top_radius is None else top_radius
        bottom = [
            (
                x + radius * math.cos(i * math.tau / sides),
                z + radius * math.sin(i * math.tau / sides),
                h,
            )
            for i in range(sides)
        ]
        top = [
            (
                x + top_radius * math.cos(i * math.tau / sides),
                z + top_radius * math.sin(i * math.tau / sides),
                h + height,
            )
            for i in range(sides)
        ]
        for i in range(sides):
            j = (i + 1) % sides
            self.polygon([bottom[i], bottom[j], top[j], top[i]], color)
        self.polygon(top, color)

    def crystal(self, pos, radius, height, color):
        x, z, h = pos
        ring = [
            (
                x + radius * math.cos(i * math.tau / 4),
                z + radius * math.sin(i * math.tau / 4),
                h + height * 0.45,
            )
            for i in range(4)
        ]
        for i in range(4):
            j = (i + 1) % 4
            self.polygon([(x, z, h + height), ring[i], ring[j]], color)
            self.polygon([(x, z, h), ring[j], ring[i]], color)

    def disk(self, pos, radius, color):
        x, z, h = pos
        self.polygon(
            [
                (
                    x + radius * math.cos(i * math.tau / 16),
                    z + radius * math.sin(i * math.tau / 16),
                    h,
                )
                for i in range(16)
            ],
            color,
            True,
        )

    def ring(self, pos, radius, color, width=2, vertical=False):
        x, z, h = pos
        points = []
        for i in range(41):
            angle = i * math.tau / 40
            p = (
                x + radius * math.cos(angle),
                z if vertical else z + radius * math.sin(angle),
                h + radius * math.sin(angle) if vertical else h,
            )
            points.append(self.project(p))
        pygame.draw.lines(self.screen, color, False, points, width)

    def tree(self, pos, size=1):
        x, z, h = pos
        self.prism(pos, 0.15 * size, 1.1 * size, (117, 82, 62), 5)
        for y, r in ((0.6, 0.8), (1.05, 0.65), (1.5, 0.43)):
            self.prism(
                (x, z, h + y * size), r * size, 0.9 * size, (67, 145 + int(y * 22), 117), 7, 0
            )

    def prepare_hero(self, game):
        """Anchor the rear-view character artwork at the player's feet in world space."""
        if self.hero_image is None:
            draw_mage(self, game)
            return None
        x, z, _ = self.world(game.player)
        feet = self.project((x, z, 0))
        cast_age = game.elapsed - max(game.last_cast.values())
        pulse = 0 if self.reduced_effects else max(0.0, 1.0 - cast_age / 0.32)
        height_world = 1.72 + 0.065 * pulse
        height = round(feet[1] - self.project((x, z, height_world))[1])
        if height not in self.hero_sizes:
            ratio = self.hero_image.get_width() / self.hero_image.get_height()
            self.hero_sizes[height] = pygame.transform.smoothscale(
                self.hero_image, (max(1, round(height * ratio)), height)
            )
        actor = self.hero_sizes[height]
        dest = actor.get_rect(midbottom=(round(feet[0]), round(feet[1])))
        self.shadow((x, z, 0.005), 0.43)
        # The crystal sits at 83% across and 20% down the transparent art.
        self._staff_tip = (x + height_world * actor.get_width() / height * 0.33,
                           z, height_world * 0.80)
        return z, actor, dest

    def draw(self, game, rect=(0, 86, 870, 514)):
        self.rect = pygame.Rect(rect)
        old_clip = self.screen.get_clip()
        self.screen.set_clip(self.rect.clip(old_clip))
        self.faces = []
        animation = 0 if self.reduced_effects else game.elapsed
        shake = 0 if self.reduced_effects else min(3, game.damage_flash * 9)
        self._camera_offset = (math.sin(animation * 83) * shake, math.cos(animation * 71) * shake)
        try:
            self.scene.draw(self, getattr(game, "stage", 0))
            if getattr(game, "stage", -1) == 2 and getattr(game, "mode", "") == "adventure":
                self.tree(self.world((435, 440)), 1.15)
            for obj in getattr(game, "objects", []):
                p = self.world(
                    obj.position, 0.4 if obj is getattr(game, "held_object", None) else 0.04
                )
                if obj.kind == "rock":
                    self.prism(p, 0.27, 0.30, (125, 161, 163), 5, 0.16)
                elif obj.kind == "seed":
                    self.crystal(p, 0.23, 0.48, (255, 168, 75))
                else:
                    self.crystal(p, 0.18, 0.60, (102, 236, 211))
            for enemy in game.enemies:
                draw_hostile(self, enemy, game)
            boss = getattr(game, "boss", None)
            if boss:
                draw_guardian(self, boss, game)
            hero = self.prepare_hero(game)
            # A floating faceted familiar follows the wizard in world space.
            px, pz, _ = self.world(game.player)
            pet_color = {
                "owl": (242, 216, 159),
                "dragon": (248, 157, 87),
                "spirit": (151, 240, 223),
            }.get(getattr(game, "companion", "owl"), (242, 216, 159))
            self.crystal(
                (px + 0.70, pz, 0.55 + math.sin(animation * 3) * 0.07), 0.18, 0.35, pet_color
            )
            for shot in game.projectiles:
                self.crystal(self.world(shot.position, 0.32), 0.10, 0.22, (255, 190, 82))
            for orb in getattr(game, "hostile_orbs", []):
                self.crystal(self.world(orb.position, 0.32), 0.11, 0.23, (255, 128, 183))
            for drop in getattr(game, "mana_drops", []):
                self.crystal(self.world(drop.position, 0.12), 0.07, 0.15, (151, 247, 224))
            self.faces.sort(key=lambda face: face[0], reverse=True)
            for depth, points, color in self.faces:
                if hero is not None and depth <= hero[0]:
                    self.screen.blit(hero[1], hero[2])
                    hero = None
                pygame.draw.polygon(self.screen, color, points)
            if hero is not None:
                self.screen.blit(hero[1], hero[2])
            self.last_face_count = len(self.faces)
            if not self.reduced_effects:
                if self._staff_tip:
                    self.glow(self.project(self._staff_tip), (103, 250, 220), 24)
                for shot in game.projectiles[-64:]:
                    point = self.project(self.world(shot.position, 0.32))
                    self.glow(point, (255, 184, 73), 20)
                    if shot.velocity.length_squared():
                        tail = shot.position - shot.velocity.normalize() * 27
                        pygame.draw.line(
                            self.screen,
                            (255, 182, 83),
                            self.project(self.world(tail, 0.32)),
                            point,
                            3,
                        )
                for orb in getattr(game, "hostile_orbs", [])[-96:]:
                    self.glow(self.project(self.world(orb.position, 0.32)), (255, 121, 180), 16)
            # Magical overlays stay legible over the solid meshes.
            for portal in getattr(game, "portals", []):
                p = self.world(portal.position, 0.55)
                color = (126, 240, 174) if portal.progress >= 1 else (216, 169, 255)
                self.ring(p, 0.48, color, 3, True)
                if portal.progress:
                    center = self.project((p[0], p[1], 0.05))
                    pygame.draw.line(
                        self.screen,
                        color,
                        (center[0] - 20, center[1]),
                        (center[0] - 20 + 40 * portal.progress, center[1]),
                        4,
                    )
            for source in list(game.enemies) + ([boss] if boss else []):
                if source.charge > 0 and source.aim is not None:
                    start = self.project(self.world(source.position, 0.25))
                    end = self.project(self.world(source.position + source.aim * 420, 0.25))
                    pygame.draw.line(self.screen, (255, 215, 132), start, end, 2)
            for points, life in game.bolts:
                if len(points) > 1:
                    pygame.draw.lines(
                        self.screen,
                        (255, 243, 172),
                        False,
                        [self.project(self.world(p, 0.35)) for p in points],
                        3,
                    )
            for particle in game.particles[-(120 if self.reduced_effects else 300) :]:
                if particle.life > 0:
                    pygame.draw.circle(
                        self.screen,
                        particle.color,
                        self.project(self.world(particle.position, 0.25)),
                        max(1, int(particle.size * particle.life / particle.total_life)),
                    )
            if game.elapsed < game.shield_until:
                color = (
                    (255, 228, 142)
                    if game.elapsed < getattr(game, "perfect_until", 0)
                    else (150, 244, 244)
                )
                self.ring(self.world(game.player, 0.7), 0.77, color, 2, True)
                self.ring(self.world(game.player, 0.04), 0.65, color, 2)
            for pos, until in getattr(game, "runes", []):
                self.ring(self.world(pos, 0.03), 0.85, (140, 250, 222), 3)
            for pos, radius, life, color in game.rings:
                self.ring(self.world(pos, 0.04), min(8, radius / 85), color, 2)
            safe = getattr(game, "safe_x", None)
            if safe is not None:
                corners = [
                    self.project(self.world(p, 0.04))
                    for p in (
                        (safe - 80, 450),
                        (safe + 80, 450),
                        (safe + 80, 600),
                        (safe - 80, 600),
                    )
                ]
                pygame.draw.polygon(self.screen, (135, 255, 171), corners, 4)
                label = self.font.render("SAFE", True, (214, 255, 214))
                self.screen.blit(label, self.project(self.world((safe - 20, 530), 0.05)))
            if getattr(game, "cursor_live", False) and getattr(game, "cursor", None) is not None:
                p = self.project(self.world(game.cursor, 0.06))
                pygame.draw.circle(self.screen, (248, 244, 195), p, 9, 2)
            for position, caption, life, color in getattr(game, "combat_popups", []):
                label = self.font.render(caption, True, color)
                center = self.project(self.world(position, 0.6))
                self.screen.blit(label, label.get_rect(center=center))
            if getattr(game, "stage", -1) == 2 and getattr(game, "mode", "") == "adventure":
                label = self.font.render(
                    f"HEART TREE  {game.tree_health} HP", True, (245, 255, 221)
                )
                self.screen.blit(
                    label, label.get_rect(center=self.project(self.world((435, 440), 2.5)))
                )
            for portal in getattr(game, "portals", []):
                label = self.font.render(
                    "SEALED" if portal.progress >= 1 else "FIST TO SEAL", True, (245, 235, 255)
                )
                self.screen.blit(
                    label, label.get_rect(center=self.project(self.world(portal.position, 1.2)))
                )
            if boss and getattr(game, "boss_phase", "") in ("crystal", "mirror"):
                if game.elapsed >= getattr(game, "boss_exposed_until", 0):
                    self.ring(
                        self.world(boss.position, 0.9),
                        1.0,
                        (196, 164, 255) if game.boss_phase == "crystal" else (143, 240, 249),
                        2,
                        True,
                    )
                else:
                    label = self.font.render("STUNNED - ATTACK", True, (255, 240, 166))
                    self.screen.blit(
                        label, label.get_rect(center=self.project(self.world(boss.position, 2.3)))
                    )
            if game.flash or game.damage_flash:
                overlay = pygame.Surface(self.rect.size, pygame.SRCALPHA)
                overlay.fill(
                    (255, 229, 249, min(130, int(game.flash * 200)))
                    if game.flash
                    else (255, 91, 91, min(90, int(game.damage_flash * 180)))
                )
                self.screen.blit(overlay, self.rect)
        finally:
            self.screen.set_clip(old_clip)
