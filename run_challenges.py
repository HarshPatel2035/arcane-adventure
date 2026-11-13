"""Small, transparent run goals, independent of rendering and gesture tracking."""

from dataclasses import dataclass


@dataclass
class Challenge:
    name: str
    target: int
    progress: int = 0
    complete: bool = False


class RunChallenges:
    """Create a fresh instance on each run; call update after the game update.

    Metrics are cumulative for the current run: game.defeated_count, game.parries,
    and the number of positive entries in game.cast_counts. Items are deliberately
    fixed so players can learn the goals. Rewards never change the source metrics.
    """

    SCORE_REWARD = 25
    MANA_REWARD = 10

    def __init__(self):
        self.items = [
            Challenge("Defeat 12 spirits", 12),
            Challenge("Land 3 perfect counters", 3),
            Challenge("Use all 5 spells", 5),
        ]

    def update(self, game):
        """Return newly completed names; pause and menus freeze all progress."""
        if game.state != "playing":
            return []
        values = (
            max(0, game.defeated_count),
            max(0, game.parries),
            sum(count > 0 for count in game.cast_counts.values()),
        )
        completed = []
        for item, value in zip(self.items, values):
            if item.complete:
                continue
            item.progress = min(item.target, max(item.progress, value))
            if item.progress < item.target:
                continue
            item.complete = True
            game.score += self.SCORE_REWARD
            game.mana = min(100, game.mana + self.MANA_REWARD)
            game.best_score = max(game.best_score, game.score)
            completed.append(item.name)
        return completed
