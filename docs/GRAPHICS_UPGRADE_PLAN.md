# Graphics upgrade plan

## Starting point

The City Rooftops 3D view has strong scenery (skyline plate, concrete texture, hero
artwork) but weak magic. Spells, shields, portals and shockwaves are thin vector lines,
enemies have little presence, and the cream HUD clashes with the dusk city. A whole
frame takes 2-3 ms to draw against a 33 ms budget at 30 FPS, so there is room to spend.

## Goals

1. Every spell reads as light: soft glow, trails, flashes and impact.
2. Enemies and the guardian are easy to read and react to being hit.
3. The arena has atmosphere: sunlight, dust, a vignette and a low-health warning.
4. The HUD matches the 3D scene with a dark "night" theme and animated meters.
5. The window can be resized or made fullscreen.

## What does not change

- Gameplay rules, gesture recognition, the camera subprocess and saved progress.
- The illustrated 2D view (F3) keeps its look and its parchment HUD.
- Renderer guarantees already covered by tests:
  - drawing never changes the game state;
  - all animation is a function of game time, so a paused frame redraws identically;
  - reduced effects (F4) removes decoration but keeps every gameplay cue.

## Design

### Light layer with bloom (`arena_fx.py`)

A black surface the size of the arena. Bright shapes are drawn on it with normal Pygame
calls, then it is added to the screen twice: once blurred (a 1/4 and 1/8 downscale,
scaled back up) for the halo and once sharp for the core. Soft radial sprites are cached.
Randomness comes from a deterministic `noise()` of positions and timers, never from the
wall clock, which keeps the pause guarantee.

### Spell and combat effects

| Element | Before | After |
|---|---|---|
| Fireball | small crystal + line | white-hot core, flame trail, embers, light on the roof |
| Reflected shot / Meteor | same crystal | cyan variant / larger, redder variant |
| Enemy orb | crystal + faint glow | magenta core with trail and roof light |
| Lightning | one straight line | jagged, flickering bolt with forks and impact flash |
| Shield | two thin rings | translucent dome, rim light, rotating meridians; gold while reflecting |
| Shockwaves | 2 px circle | thick fading ground wave with an echo ring |
| Ultimate | pale wash | light pillar, radial rays and a large shockwave |
| Particles | flat dots | glowing streaks that follow their motion |
| Portals | thin ring | dark core, swirling arcs, sparks, progress arc |
| Telekinesis | lifted prop only | energy tether from the staff to the prop |
| Aim warnings | plain line | pulsing dashed beam with a charging glow |

### Characters

- Glowing eyes by enemy type, a white flash when hit, health pips for multi-hit enemies.
- Guardian: phase-colored aura and roof light, a translucent phase dome, charge glow.
- Hero: staff glow plus a colored flash for 0.3 s after each cast.

The hit flash needs one new timestamp per enemy (`hit_until`), set where damage is applied.

### Atmosphere

Warm sunlight from the upper left (cached per stage), drifting dust motes, a soft
vignette, and a red edge pulse at 30 health or less. All disabled by reduced effects.

### Night HUD (`hud_theme.py`)

`GameView.panel()` and `GameView.text()` pass colors through a theme. The night theme
maps light parchment fills to dark glass and dark ink to light text, and leaves accent
colors alone. The 3D view uses night; the 2D view keeps day. Health, mana and guardian
bars ease toward their value and show a trailing "damage" segment.

### Window

`pygame.SCALED | pygame.RESIZABLE` keeps the 1280x720 layout and scales it. F or F11
toggles fullscreen. If the display refuses scaled mode the game falls back to the fixed
window.

## Verification

- `tools/render_gallery.py` renders nine fixed scenes and prints draw time per scene.
  It was run before the change for comparison.
- New unit tests for the pure helpers (noise, bolt paths, theme mapping, meter easing).
- Existing renderer tests extended to the new effects: no mutation, pause determinism,
  clip preserved, reduced effects differs.
- Target: under 12 ms per frame in the heaviest scene on this Mac.
- Not verifiable headlessly: live webcam responsiveness and how it feels to play.
