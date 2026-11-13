from spell_engine import SpellGame, Enemy


def test_streak_rewards_expire_and_damage_breaks_chain():
    game = SpellGame(seed=1)
    game.reset()
    game.spawn_timer = 999
    for i in range(5):
        enemy = Enemy(200 + i * 25, 300, 0)
        game.enemies.append(enemy)
        game.defeat(enemy, (100, 200, 180))
    assert game.score == 75 and game.kill_streak == 5
    game.state = "paused"
    game.update(0.1)
    assert game.kill_streak == 5 and game.elapsed == 0
    game.state = "playing"
    game.hurt(20)
    assert game.kill_streak == 0 and game.best_kill_streak == 5
    for _ in range(41):
        game.update(0.1)
    assert not game.combat_popups
    game.reset()
    assert game.best_kill_streak == 0
