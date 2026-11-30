"""The browser bridge must publish valid JSON for every kind of scene."""

import json

import pytest

from meadow_game import snapshot_state
from tools.render_gallery import SCENES

NO_CAMERA = (None, 0, [], None, "Keyboard-only mode")


@pytest.mark.parametrize("name", sorted(SCENES))
def test_every_scene_serializes_to_strict_json(name):
    game = SCENES[name]()
    state = json.loads(json.dumps(snapshot_state(game, NO_CAMERA, 1), allow_nan=False))
    assert state["state"] == game.state
    assert len(state["enemies"]) == len(game.enemies)
    assert len(state["projectiles"]) == len(game.projectiles)
