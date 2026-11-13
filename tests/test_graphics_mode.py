"""The optional arena renderer must be view-only and respect its screen region."""

import pickle

import pygame
import pytest

from arcane_adventure import AdventureGame, AdventureView


@pytest.fixture
def screen():
    pygame.init()
    surface = pygame.display.set_mode((1280, 720))
    yield surface
    pygame.quit()


@pytest.mark.parametrize("stage", range(5))
def test_3d_full_view_renders_each_encounter_without_mutating_game(screen, stage):
    game = AdventureGame(seed=8)
    game.reset()
    game.enter_stage(stage)
    game.spawn_timer = 999
    if stage == 4:
        game.next_boss_at = 0
        game.update(0.01)
    before = pickle.dumps(game.__dict__)
    view = AdventureView(screen, graphics="3d")
    view.draw(game, (None, 0, [], None, "Keyboard-only mode"), 30, True, True)
    assert pickle.dumps(game.__dict__) == before
    assert screen.get_clip() == screen.get_rect()
    assert view.arena_3d is not None


def test_graphics_toggle_preserves_live_game_state(screen):
    game = AdventureGame(seed=3)
    game.reset()
    game.cast("Shield")
    game.cast("Fireball")
    view = AdventureView(screen, graphics="2d")
    before = pickle.dumps(game.__dict__)
    for expected in ("3d", "2d", "3d"):
        view.toggle_graphics()
        assert view.graphics == expected
        view.draw_arena(game)
        assert pickle.dumps(game.__dict__) == before


def test_3d_renderer_preserves_clip_and_pixels_outside_arena(screen):
    from arena_3d import Arena3DRenderer

    game = AdventureGame(seed=2)
    game.reset()
    sentinel = (213, 41, 171)
    screen.fill(sentinel)
    arena = pygame.Rect(0, 86, 870, 514)
    caller_clip = pygame.Rect(5, 8, 1200, 700)
    screen.set_clip(caller_clip)
    Arena3DRenderer(screen).draw(game, rect=arena)
    assert screen.get_clip() == caller_clip
    pixels = pygame.surfarray.array3d(screen)
    # HUD, footer, sidebar, and any part excluded by the caller's clip are intact.
    assert (pixels[:, :86] == sentinel).all()
    assert (pixels[:, 600:] == sentinel).all()
    assert (pixels[870:, :] == sentinel).all()
    assert (pixels[:5, :] == sentinel).all()
    assert (pixels[5:870, 86:600] != sentinel).any()
