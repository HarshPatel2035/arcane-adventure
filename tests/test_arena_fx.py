"""Light-layer helpers: deterministic, bounded, and confined to the arena rectangle."""

import pygame
import pytest

import arena_fx as fx


@pytest.fixture
def screen():
    pygame.init()
    surface = pygame.display.set_mode((400, 300))
    yield surface
    pygame.quit()


def test_noise_is_deterministic_and_stays_in_unit_range():
    values = [fx.noise(i, 3.5, -2) for i in range(200)]
    assert values == [fx.noise(i, 3.5, -2) for i in range(200)]
    assert all(0.0 <= value < 1.0 for value in values)
    assert len({round(value, 3) for value in values}) > 150  # well spread, not constant


def test_jagged_path_keeps_endpoints_and_repeats_for_the_same_seed():
    start, end = (10, 20), (310, 180)
    path = fx.jagged_path(start, end, seed=7)
    assert path[0] == pytest.approx(start) and path[-1] == pytest.approx(end)
    assert len(path) >= 4
    assert path == fx.jagged_path(start, end, seed=7)
    assert path != fx.jagged_path(start, end, seed=8)


def test_jagged_path_stays_near_the_straight_line():
    start, end = pygame.Vector2(0, 0), pygame.Vector2(400, 0)
    for seed in range(20):
        for x, y in fx.jagged_path(start, end, seed=seed, sway=0.1):
            assert abs(y) <= 0.1 * 240 + 1e-6
            assert -1 <= x <= 401


def test_jagged_path_handles_a_zero_length_segment():
    assert fx.jagged_path((5, 5), (5, 5), seed=1) == [(5, 5), (5, 5)]


def test_scale_color_clamps_to_valid_channels():
    assert fx.scale_color((200, 100, 0), 2) == (255, 200, 0)
    assert fx.scale_color((200, 100, 50), 0.5) == (100, 50, 25)
    assert fx.scale_color((200, 100, 50), -1) == (0, 0, 0)


def test_empty_light_layer_leaves_the_screen_unchanged(screen):
    screen.fill((40, 50, 60))
    before = pygame.surfarray.array3d(screen).copy()
    layer = fx.LightLayer()
    layer.begin(pygame.Rect(50, 40, 300, 200))
    layer.finish(screen)
    assert (pygame.surfarray.array3d(screen) == before).all()


def test_light_is_added_inside_the_arena_and_blooms_outward(screen):
    screen.fill((20, 20, 20))
    rect = pygame.Rect(50, 40, 300, 200)
    layer = fx.LightLayer()
    layer.begin(rect)
    layer.circle((200, 140), (255, 180, 60), 6)
    screen.set_clip(rect)
    layer.finish(screen)
    screen.set_clip(None)
    pixels = pygame.surfarray.array3d(screen)
    assert pixels[200, 140, 0] == 255  # sharp core
    assert pixels[200 + 14, 140, 0] > 20  # halo reaches past the 6 px shape
    assert pixels[200 + 14, 140, 0] < pixels[200, 140, 0]
    assert (pixels[:50] == 20).all() and (pixels[350:] == 20).all()  # outside the arena
    assert (pixels[:, :40] == 20).all() and (pixels[:, 240:] == 20).all()


def test_glow_sprites_are_cached_and_the_cache_is_bounded(screen):
    layer = fx.LightLayer()
    layer.begin(pygame.Rect(0, 0, 400, 300))
    layer.glow((100, 100), (255, 200, 80), 20)
    layer.glow((150, 100), (255, 200, 80), 20)
    assert len(layer._sprites) == 1
    for radius in range(2, 2 * fx.MAX_CACHED_SPRITES + 40, 2):
        layer.glow((200, 150), (10, 200, 255), radius)
    assert len(layer._sprites) <= fx.MAX_CACHED_SPRITES


def test_glow_ignores_degenerate_radius_and_strength(screen):
    layer = fx.LightLayer()
    layer.begin(pygame.Rect(0, 0, 400, 300))
    layer.glow((100, 100), (255, 200, 80), 0)
    layer.glow((100, 100), (255, 200, 80), 20, strength=0)
    assert not pygame.surfarray.array3d(layer.surface).any()


def test_dome_sprite_is_transparent_outside_and_brightest_at_the_rim(screen):
    dome = fx.dome_sprite((120, 235, 255), 40)
    size = dome.get_width()
    assert dome.get_at((0, 0)).a == 0
    center = dome.get_at((size // 2, size // 2)).a
    rim = dome.get_at((size // 2 + 37, size // 2)).a
    assert 0 < center < rim
