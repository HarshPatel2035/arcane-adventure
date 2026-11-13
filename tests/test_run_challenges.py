from types import SimpleNamespace

from run_challenges import RunChallenges


def game(**changes):
    values = dict(
        state="playing",
        defeated_count=0,
        parries=0,
        cast_counts={name: 0 for name in ("fire", "shield", "lightning", "push", "ultimate")},
        score=0,
        mana=50,
        best_score=0,
    )
    values.update(changes)
    return SimpleNamespace(**values)


def test_partial_progress_and_fresh_run():
    g = game(defeated_count=6, parries=2)
    goals = RunChallenges()
    assert goals.update(g) == []
    assert [item.progress for item in goals.items] == [6, 2, 0]
    assert g.score == 0 and g.mana == 50
    assert [item.progress for item in RunChallenges().items] == [0, 0, 0]


def test_each_goal_rewards_once_and_caps_mana():
    g = game(defeated_count=30, parries=10, mana=95)
    g.cast_counts = {key: 4 for key in g.cast_counts}
    goals = RunChallenges()
    assert len(goals.update(g)) == 3
    assert all(item.complete for item in goals.items)
    assert [item.progress for item in goals.items] == [12, 3, 5]
    assert g.score == g.best_score == 75 and g.mana == 100
    assert goals.update(g) == []
    assert g.score == 75 and g.mana == 100


def test_menus_freeze_progress_and_do_not_award():
    goals = RunChallenges()
    g = game(defeated_count=12)
    for state in ("start", "paused", "upgrade", "victory", "gameover"):
        g.state = state
        assert goals.update(g) == []
        assert goals.items[0].progress == 0
        assert g.score == 0
    g.state = "playing"
    assert goals.update(g) == ["Defeat 12 spirits"]
    assert g.score == 25 and g.mana == 60


def test_variety_counts_distinct_spells_not_total_casts():
    goals = RunChallenges()
    g = game()
    g.cast_counts["fire"] = 100
    goals.update(g)
    assert goals.items[2].progress == 1 and not goals.items[2].complete
