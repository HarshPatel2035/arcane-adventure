"""Rich and reduced 3D presentation must stay deterministic and simulation-free."""

import pickle

import pygame
import pytest

from arcane_adventure import AdventureGame
from arena_3d import Arena3DRenderer
import spell_engine as base


@pytest.fixture
def scene():
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    game = AdventureGame(seed=9)
    game.reset()
    game.enter_stage(4)
    game.spawn_timer = 999
    game.next_boss_at = 0
    game.update(0.01)
    game.cast("Shield")
    game.projectiles.append(base.Projectile(pygame.Vector2(400, 380), pygame.Vector2(0, -200)))
    game.hostile_orbs.append(base.HostileOrb(pygame.Vector2(480, 350), pygame.Vector2(0, 150)))
    game.burst((435, 450), (255, 186, 80), 30)
    yield screen, game
    pygame.quit()


@pytest.mark.parametrize("reduced", [False, True])
def test_quality_modes_render_without_mutating_game(scene, reduced):
    screen, game = scene
    renderer = Arena3DRenderer(screen)
    renderer.reduced_effects = reduced
    before = pickle.dumps(game.__dict__)
    renderer.draw(game)
    assert pickle.dumps(game.__dict__) == before
    assert renderer.last_face_count > 0
    assert screen.get_clip() == screen.get_rect()


def test_reduced_effects_changes_presentation_only(scene):
    screen, game = scene
    renderer = Arena3DRenderer(screen)
    before = pickle.dumps(game.__dict__)
    renderer.reduced_effects = False
    renderer.draw(game)
    rich = pygame.surfarray.array3d(screen).copy()
    renderer.reduced_effects = True
    renderer.draw(game)
    reduced = pygame.surfarray.array3d(screen)
    assert (rich != reduced).any(), "Reduced effects must actually change the rendered work"
    assert pickle.dumps(game.__dict__) == before


@pytest.mark.parametrize("reduced", [False, True])
def test_paused_animation_uses_simulation_time(scene, monkeypatch, reduced):
    screen, game = scene
    game.state = "paused"
    renderer = Arena3DRenderer(screen)
    renderer.reduced_effects = reduced
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 1000)
    renderer.draw(game)
    paused = pygame.surfarray.array3d(screen).copy()
    before = pickle.dumps(game.__dict__)
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 61000)
    game.update(0.1)
    renderer.draw(game)
    assert (pygame.surfarray.array3d(screen) == paused).all()
    assert pickle.dumps(game.__dict__) == before


def test_winning_attack_settles_challenges_once_before_freezing():
    game = AdventureGame(seed=4)
    game.reset()
    game.enter_stage(4)
    game.boss = base.Boss(435, 265, 1, 18)
    game.boss_phase = "storm"
    game.defeated_count = 11
    game.parries = 3
    for name in base.SPELLS[:-1]:
        game.cast_counts[name] = 1
    game.enemies = [base.Enemy(200, 300, 0)]
    game.mana = 100
    assert game.cast("Ultimate")
    assert game.state == "victory"
    assert all(challenge.complete for challenge in game.challenges.items)
    score = game.score
    mana = game.mana
    assert game.challenges.update(game) == []
    game.update(0.1)
    assert (game.score, game.mana) == (score, mana)
    game.reset()
    assert all(not item.complete and item.progress == 0 for item in game.challenges.items)
