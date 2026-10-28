"""Hard mode, saved top scores and spellbook pose drawings."""

import json

import pygame
import pytest

import spell_engine as b
from arcane_adventure import HARD, SCOREBOARD_SIZE, AdventureGame, AdventureView, load_profile


def fresh(**kwargs):
    game = AdventureGame(seed=4, **kwargs)
    game.reset()
    game.state = "playing"
    game.spawn_timer = 999
    return game


def test_hard_mode_scales_damage_speed_and_spawns():
    game = fresh(companion="owl")
    game.hurt(20)
    assert game.health == 100 - round(20 * HARD["damage"])
    assert game.spawn_scale == HARD["spawn"]
    game.stage, game.stage_spawned = 1, 0
    game.spawn_enemy()  # stage 1 opens with a swarm of three
    assert [e.speed for e in game.enemies] == pytest.approx(
        [85 * HARD["speed"], 82 * HARD["speed"], 82 * HARD["speed"]]
    )


def finish(game, score, state="gameover"):
    game.reset()
    game.score = score
    game.state = state
    return game.record_run()


def test_top_scores_are_sorted_capped_recorded_once_and_saved(tmp_path):
    path = tmp_path / "profile.json"
    game = AdventureGame(profile_path=path)
    for score in (300, 900, 100, 500, 700, 200):
        finish(game, score)
    board = [entry["score"] for entry in game.profile["scores"]]
    assert board == [900, 700, 500, 300, 200] and len(board) == SCOREBOARD_SIZE
    assert game.record_run() == game.profile["scores"]  # same run is not added twice
    assert not game.new_record
    finish(game, 1500, "victory")
    assert game.new_record and game.profile["scores"][0]["won"]
    saved = AdventureGame(profile_path=path).profile["scores"]
    assert [entry["score"] for entry in saved] == [1500, 900, 700, 500, 300]


def test_old_and_corrupt_profile_values_are_handled(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({
        "skin": "gold",
        "difficulty": "easy",
        "calibration": [0.2, 0.8],
        "scores": [{"score": "x"}, {"score": 50, "mode": "adventure", "difficulty": "easy"}],
    }))
    profile = load_profile(path)
    # Settings from older versions (robes, difficulty, calibration) are dropped.
    assert not {"skin", "difficulty", "calibration"} & set(profile)
    assert [entry["score"] for entry in profile["scores"]] == [50]


def test_screens_render_with_pose_drawings():
    pygame.init()
    try:
        screen = pygame.display.set_mode((1280, 720))
        view = AdventureView(screen)
        game = AdventureGame()
        view.draw(game, (None, 0, [], None, ""), 30, False, True)
        assert set(view.buttons) >= {"motion", "primary"}
        assert not any(key.startswith(("skin_", "difficulty", "calibrate")) for key in view.buttons)
        finish(game, 120)
        view.draw(game, (None, 0, [], None, ""), 30, True, True)
        for pose in range(5):
            glyph = b.pose_glyph(pose)
            assert glyph.get_at((0, 0)).a == 0  # transparent corners
            assert any(glyph.get_at((x, y)).a > 200 for x in range(28) for y in range(30))
    finally:
        pygame.quit()
