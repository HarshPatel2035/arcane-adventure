"""Render a fixed gallery of game scenes headlessly for visual review and timing.

Run: ./.venv/bin/python tools/render_gallery.py [--out reports/gallery] [--graphics 3d]
Each scene is built from a seeded game, so the same code always produces the same
picture. Prints the average arena draw time per scene. No window, audio or webcam.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

import spell_engine as base  # noqa: E402
from arcane_adventure import AdventureGame, AdventureView  # noqa: E402

SNAPSHOT = (None, 0, [], None, "Keyboard-only mode")
TIMING_FRAMES = 20


def fresh(stage=0, seed=11, **kwargs):
    game = AdventureGame(seed=seed, **kwargs)
    game.reset()
    game.state = "playing"
    if stage:
        game.enter_stage(stage)
    return game


def advance(game, seconds, cast=()):
    """Step the simulation; keep the wizard alive so the scene stays in play."""
    for frame in range(int(seconds * 30)):
        for when, spell in cast:
            if frame == int(when * 30):
                game.mana = 100
                game.cast(spell)
        game.health = 100
        game.tree_health = 100
        game.update(1 / 30)


def scene_menu():
    return AdventureGame(seed=11)


def scene_combat():
    game = fresh(1)
    game.steer(0.42)
    advance(game, 4.95, cast=((3.6, "Fireball"), (4.2, "Fireball"), (4.8, "Fireball")))
    return game


def scene_shield_lightning():
    game = fresh(1, companion="spirit")
    advance(game, 4.0)
    game.hostile_orbs.append(base.HostileOrb(game.player + pygame.Vector2(-60, -150), pygame.Vector2(40, 200)))
    game.hostile_orbs.append(base.HostileOrb(game.player + pygame.Vector2(90, -230), pygame.Vector2(-30, 200)))
    advance(game, 0.3, cast=((0.0, "Shield"), (0.2, "Lightning")))
    return game


def scene_tree():
    game = fresh(2, companion="dragon")
    advance(game, 6.0, cast=((5.5, "Fireball"), (5.8, "Telekinesis")))
    return game


def scene_portals():
    game = fresh(3)
    game.player.x = game.portals[0].position.x
    advance(game, 2.6, cast=((1.2, "Shield"),))
    return game


def scene_boss(phase="crystal"):
    game = fresh(4)
    game.next_boss_at = 0
    advance(game, 2.0)
    if phase == "storm":
        for enemy in list(game.enemies):
            game.damage_enemy(enemy, 9, "Lightning")
        advance(game, 0.2)
        game.damage_boss(2, "Counter")
        game.damage_boss(8)
        advance(game, 6.2, cast=((5.9, "Fireball"),))
    return game


def scene_ultimate():
    game = fresh(1)
    advance(game, 5.0, cast=((4.85, "Ultimate"),))
    return game


def scene_gameover():
    game = fresh(1)
    advance(game, 3.0)
    game.score = 640
    game.state = "gameover"
    game.record_run()
    return game


def scene_upgrade():
    game = fresh(1)
    advance(game, 2.0)
    game.finish_stage()
    return game


def scene_paused():
    game = scene_combat()
    game.state = "paused"
    return game


SCENES = {
    "01-menu": scene_menu,
    "02-combat": scene_combat,
    "03-shield-lightning": scene_shield_lightning,
    "04-heart-tree": scene_tree,
    "05-portals": scene_portals,
    "06-boss-crystal": scene_boss,
    "07-boss-storm": lambda: scene_boss("storm"),
    "08-ultimate": scene_ultimate,
    "09-gameover": scene_gameover,
    "10-upgrade": scene_upgrade,
    "11-paused": scene_paused,
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "gallery")
    parser.add_argument("--graphics", choices=("2d", "3d"), default="3d")
    parser.add_argument("--reduced-effects", action="store_true")
    parser.add_argument("--only", help="Render just the scenes whose name contains this text")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    pygame.init()
    screen = pygame.display.set_mode((base.WIDTH, base.HEIGHT))
    view = AdventureView(screen, graphics=args.graphics, reduced_effects=args.reduced_effects)
    for name, build in SCENES.items():
        if args.only and args.only not in name:
            continue
        game = build()
        view.draw(game, SNAPSHOT, 30, True, True)
        pygame.image.save(screen, str(args.out / f"{name}.png"))
        started = time.perf_counter()
        for _ in range(TIMING_FRAMES):
            view.draw_arena(game)
        arena_ms = (time.perf_counter() - started) * 1000 / TIMING_FRAMES
        started = time.perf_counter()
        for _ in range(TIMING_FRAMES):
            view.draw(game, SNAPSHOT, 30, True, True)
        frame_ms = (time.perf_counter() - started) * 1000 / TIMING_FRAMES
        print(f"{name}: arena {arena_ms:5.1f} ms, whole frame {frame_ms:5.1f} ms")
    pygame.quit()
    print(f"Saved to {args.out}")


if __name__ == "__main__":
    main()
