"""Rich 3D effects: view-only, repeatable, confined to the arena, and actually visible."""

import pickle

import pygame
import pytest

import spell_engine as base
from arcane_adventure import HIT_FLASH_SECONDS, AdventureGame, AdventureView, open_window
from arena_3d import Arena3DRenderer, stack_popup
from tools.render_gallery import SCENES, SNAPSHOT

ARENA = pygame.Rect(0, 86, 870, 514)
SENTINEL = (213, 41, 171)


@pytest.fixture
def screen():
    pygame.init()
    surface = pygame.display.set_mode((1280, 720))
    yield surface
    pygame.quit()


def pixels(surface):
    return pygame.surfarray.array3d(surface).astype(int)


def playing_game(seed=6):
    game = AdventureGame(seed=seed)
    game.reset()
    game.state = "playing"
    game.spawn_timer = 999
    return game


@pytest.mark.parametrize("name", sorted(SCENES))
def test_every_gallery_scene_renders_without_touching_the_game(screen, name):
    game = SCENES[name]()
    renderer = Arena3DRenderer(screen)
    before = pickle.dumps(game.__dict__)
    screen.fill(SENTINEL)
    renderer.draw(game, rect=ARENA)
    first = pixels(screen)
    renderer.draw(game, rect=ARENA)
    assert (pixels(screen) == first).all(), "the same game state must redraw identically"
    assert pickle.dumps(game.__dict__) == before
    assert screen.get_clip() == screen.get_rect()
    assert (first[:, :86] == SENTINEL).all() and (first[:, 600:] == SENTINEL).all()
    assert (first[870:] == SENTINEL).all()


@pytest.mark.parametrize(
    "name", ["02-combat", "03-shield-lightning", "05-portals", "07-boss-storm", "08-ultimate"]
)
def test_reduced_effects_removes_the_rich_layer(screen, name):
    game = SCENES[name]()
    renderer = Arena3DRenderer(screen)
    renderer.draw(game, rect=ARENA)
    rich = pixels(screen)
    renderer.reduced_effects = True
    renderer.draw(game, rect=ARENA)
    assert (pixels(screen) != rich).any()


def test_rich_mode_draws_shots_as_light_instead_of_solid_gems(screen):
    game = playing_game()
    for x in (300, 435, 560):
        game.projectiles.append(base.Projectile(pygame.Vector2(x, 320), pygame.Vector2(0, -400)))
    rich, reduced = Arena3DRenderer(screen), Arena3DRenderer(screen)
    reduced.reduced_effects = True
    rich.draw(game, rect=ARENA)
    reduced.draw(game, rect=ARENA)
    assert rich.last_face_count < reduced.last_face_count


def test_a_fireball_lights_up_the_roof_around_it(screen):
    game = playing_game()
    renderer = Arena3DRenderer(screen)
    renderer.draw(game, rect=ARENA)
    dark = pixels(screen)
    shot = base.Projectile(pygame.Vector2(435, 300), pygame.Vector2(0, -400))
    game.projectiles.append(shot)
    renderer.draw(game, rect=ARENA)
    lit = pixels(screen)
    x, y = (round(v) for v in renderer.project(renderer.world(shot.position, 0.32)))
    around = (slice(x - 40, x + 40), slice(y - 40, y + 40))
    assert lit[around].sum() > dark[around].sum() * 1.15
    assert (lit[around][:, :, 0] >= lit[around][:, :, 2]).mean() > 0.9  # warm, not blue


def test_damage_marks_enemies_and_the_guardian_for_a_hit_flash():
    game = playing_game()
    enemy = base.Enemy(300, 300, 0)
    enemy.kind, enemy.hp, enemy.max_hp, enemy.exposed_until = "archer", 2, 2, 0
    game.enemies.append(enemy)
    game.damage_enemy(enemy, 1, "Lightning")
    assert enemy.hit_until == pytest.approx(game.elapsed + HIT_FLASH_SECONDS)
    game.boss = base.Boss(435, 265, 10, 18)
    game.boss_phase = "storm"
    boss = game.boss
    game.damage_boss(1)
    assert boss.hit_until == pytest.approx(game.elapsed + HIT_FLASH_SECONDS)


def test_a_hit_enemy_flashes_brighter(screen):
    game = playing_game()
    enemy = base.Enemy(435, 300, 0)
    enemy.kind, enemy.hp, enemy.max_hp, enemy.exposed_until = "archer", 2, 2, 0
    game.enemies.append(enemy)
    renderer = Arena3DRenderer(screen)
    renderer.draw(game, rect=ARENA)
    calm = pixels(screen)
    enemy.hit_until = game.elapsed + HIT_FLASH_SECONDS
    renderer.draw(game, rect=ARENA)
    x, y = (round(v) for v in renderer.project(renderer.world(enemy.position, 0.5)))
    around = (slice(x - 25, x + 25), slice(y - 25, y + 25))
    assert pixels(screen)[around].sum() > calm[around].sum()


def test_low_health_reddens_the_arena_edges(screen):
    game = playing_game()
    renderer = Arena3DRenderer(screen)
    game.health = 31
    renderer.draw(game, rect=ARENA)
    healthy = pixels(screen)
    game.health = 30
    renderer.draw(game, rect=ARENA)
    hurt = pixels(screen)
    edge = (slice(0, 30), slice(120, 560))
    assert hurt[edge][:, :, 0].mean() > healthy[edge][:, :, 0].mean() + 5
    centre = (slice(380, 480), slice(300, 400))
    assert (hurt[centre] == healthy[centre]).all()  # the warning never covers the fight


def test_simultaneous_popups_are_stacked_not_overprinted():
    placed = []
    boxes = [stack_popup(pygame.Rect(100, 200, 44, 20), placed) for _ in range(4)]
    for index, box in enumerate(boxes):
        assert box.collidelist(boxes[:index]) < 0
    assert boxes[0].topleft == (100, 200)
    assert [box.y for box in boxes] == sorted((box.y for box in boxes), reverse=True)


def test_3d_view_uses_the_night_hud_and_2d_keeps_parchment(screen):
    game = AdventureGame(seed=3)
    game.reset()
    view = AdventureView(screen, graphics="3d")
    assert view.theme == "night"
    view.draw(game, SNAPSHOT, 30, True, True)
    night = sum(screen.get_at((1270, 10))[:3])
    view.toggle_graphics()
    assert view.theme == "day"
    view.draw(game, SNAPSHOT, 30, True, True)
    day = sum(screen.get_at((1270, 10))[:3])
    assert night < 120 < 600 < day


def test_hud_bars_slide_instead_of_jumping(screen):
    view = AdventureView(screen, graphics="3d")
    assert view.eased("HEALTH", 100) == (100, 100)
    shown, trail = view.eased("HEALTH", 40)
    assert 40 < shown < 100 and trail == 100


def test_window_falls_back_to_fixed_size_when_scaling_is_refused(monkeypatch):
    calls = []

    def set_mode(size, flags=0):
        calls.append((size, flags))
        if flags:
            raise pygame.error("no scaled renderer")
        return "fixed"

    monkeypatch.setattr(pygame.display, "set_mode", set_mode)
    assert open_window() == "fixed"
    assert calls == [((1280, 720), pygame.SCALED | pygame.RESIZABLE), ((1280, 720), 0)]
