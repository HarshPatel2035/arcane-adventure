# Arcane Adventure play-through checklist

Close the older game and run:

```bash
cd "$HOME/Desktop/Hand Gesture Game "
./.venv/bin/python arcane_adventure.py
```

The title should be **Arcane Adventure - The Enchanted Grove**. Select Adventure and a
companion at camp; press Space. Start with motion spells OFF.

1. **Feedback and movement:** move left/right; lower your hand to stop. Look at the
   recognized spell, confidence, cooldown and mana messages. Compare with A/D and keys
   1–5 if a gesture is unreliable. Losing camera tracking should not replay old spells.
2. **Upgrades:** complete the first wave. Combat must freeze while three cards appear.
   Move your hand to highlight one, hold steady, then make a fist after releasing the
   entry pose. The selection should happen once. Mouse, keys 1–3 and Space also work.
   Watch for the selected effect (two fireballs, three counter shots, longer chain, etc.).
3. **Enemies:** identify gold-marked archers, clustered swarms, shield-shaped golems and
   plus-marked healers. Fireballs should bounce off armored golems; pointing exposes
   them for 4 seconds. Try lightning and splash attacks against groups.
4. **Heart Tree:** protect it for 35 seconds. Enemies reaching it reduce its health.
   Push them back with telekinesis. The encounter should fail if the tree reaches zero.
5. **Portals:** move beneath each of the three purple portals and make a fist. A shield
   held there for 0.9 seconds should fill its bar and seal it. Seal all three to advance.
6. **Props:** line up the pale cursor near a rock/seed/crystal and point. Once lifted,
   the wizard should stay still while your hand drags the prop. Palm throws it; lowering
   your hand places it. Move a rock into a shot's path, and throw a seed at a group.
   Point -> palm should turn the throw into a stronger Meteor attack.
7. **Guardian:** break both purple crystals; ordinary attacks should not hurt the
   protected boss first. Then counter a pink shot into its mirror shield and attack in
   the 4-second opening. Below half health, enter the green lane before the storm hits.
   Defeat it to reach victory. R restarts; Return to camp lets you change your build.
8. **Companions:** compare Owl mana collection, Dragon hit blocking and Spirit
   target marks/4-second combos.
9. **Optional motions:** pause with P, enable motion with O, then resume. Sweep an open
   palm for Wind Slash; make a circle with a peace sign for Rune Ward; hold a steady
   fist for 1.3 seconds for Charged Ward. Check mana use and cooldowns. Z/X/V provide
   keyboard comparisons. Small movements/two hands should not accidentally trigger them.
10. **Pause and Endless:** pause during a projectile warning, drag or storm. Timers and
    objects should freeze, then resume cleanly. Try Endless from camp and verify another
    guardian appears after defeat and upgrade selection.

11. **Top scores:** finish two runs. The end screen should list the top runs and show
    "New high score!" only when you beat the best saved score.

Quick guardian check:

```bash
./.venv/bin/python arcane_adventure.py --boss-practice
```

Keyboard-only check:

```bash
./.venv/bin/python arcane_adventure.py --no-camera
```

In keyboard mode, 4 lifts a nearby prop, arrows drag it, and 1 throws. Normal spells are
1 Fireball, 2 Shield, 3 Lightning, 4 Telekinesis, 5 Ultimate. P opens the help/pause screen.

Automated checks cover the mechanics and progression. Your play-through should focus on
recognition reliability, menu confirmation, motion sensitivity, readability, sound and
whether the tree/guardian difficulty feels fair. Note the encounter and action for any bug.

## 3D and combat-feedback checks

The default 3D arena opens with a City rooftops menu. Check that the skyline and weathered concrete are visible. Press F3 (or Fn+F3) mid-fight to compare
with the illustrated view; position, health, mana and enemies should remain unchanged.
Check tree health, portal labels, the guardian shield, safe lanes, lifted props and
spell aiming in both views. Build a CHAIN by defeating enemies less than four seconds
apart. Five defeats give a +25 bonus; later milestones increase it up to +75. Damage
or a four-second gap breaks the chain. Floating reward/damage numbers should fade.

Run `.venv/bin/python tools/check_game.py` for the automated validation command.

## Atmosphere update

- Compare the sky and scenery in different encounters; cast spells to see staff
  animation, glowing shots, and trails. Damage briefly shakes only the arena.
- Press F4 to reduce effects: shake and decorative glows should stop; dangerous shots,
  shields, portals, safe lanes and the game state must remain visible and unchanged.
- Pause during an effect. Its animation should freeze until you resume.
- Complete each run challenge and check the one-time +25 score/+10 mana reward.
  Continue playing to ensure it is not awarded twice; restart to reset the goals.
- Compare live webcam responsiveness in rich and reduced-effects modes.

## Graphics upgrade checks

- Press F: fullscreen should keep the picture proportions; mouse clicks must still hit the
  buttons. Press F again to return, and try dragging a window corner.
- With the webcam on, cast every spell: frame rate (bottom left) should stay near 30.
- Check that shots, warning lines and the green safe lane are easy to read during busy fights.
- Drop to 30 health or less: the arena edges and health bar should pulse.
