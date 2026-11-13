# Next-level upgrade blueprint

## Scope and acceptance criteria

Keep the current adventure, trained gestures, camera subprocess and saved progression.
Improve the arena presentation and combat feedback without requiring a new training dataset.
All existing mechanics must remain playable, including tree defense, portals, draggable props,
three guardian phases, motion spells and companion abilities.

## Implementation sequence

1. Inspect the current spell engine, view and tests. Run the existing headless suite.
2. Add an optional low-poly arena renderer based on real 3D vertices, perspective projection,
   depth sorting and directional lighting. Use Pygame to draw the projected polygons;
   keep the existing HUD, camera preview and menus. This is a software-rendered 3D scene,
   not a GPU game-engine migration. Gameplay remains on its existing two-dimensional plane.
3. Add a renderer selection control and retain the illustrated presentation as a fallback.
   Both views must use the same world state and collision rules.
4. Improve combat feedback and rewarding score sequences inside the spell engine without
   changing gesture classifications or the camera protocol.
5. Validate regression behavior, render representative scenes and check the final integration.
   Live camera responsiveness, actual frame rate and visual readability remain manual checks.

## Local validation command and hook use

From the project directory:

```bash
./.venv/bin/python tools/check_game.py
```

This command runs pytest headlessly with a five-minute timeout and returns its exit status.
A failed suite returns nonzero; timeout returns 124. It uses a temporary Matplotlib config
folder and disables unrelated third-party pytest plugin auto-loading. It neither opens the
webcam nor installs software. The camera regression uses synthetic frames in a subprocess.

It can be invoked by a local pre-commit or editor hook as the same command above. No hook
is installed automatically, and no global agent, Git or editor configuration is changed.
For a longer check, use `--timeout 600`.

## Manual acceptance checks

- Compare the illustrated and 3D arena presentations with the same run.
- Verify that hand steering, shields and impacts match the visible characters.
- Check projectiles, warning lines, safe lanes, tree health, portals and guardian crystals.
- Drag and throw each prop; verify its visible position agrees with collision behavior.
- Pause and resume in each presentation; confirm overlays remain readable.
- Compare frame rate with webcam recognition enabled on the target Mac.
- Confirm combat rewards reset cleanly on damage, restart and new encounters as documented.

Do not treat a headless render or synthetic camera test as evidence of live camera latency
or difficulty balance. Keep those limits in the release notes.
