"""Local browser presentation bridge. Simulation and webcam inference stay in Python."""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Lock, Thread
import json
import math
import time
import webbrowser

import pygame
import spell_engine as base
from arcane_adventure import AdventureGame, STAGES, UPGRADES, apply_input, handle_button


def vector(value):
    return [float(value[0]), float(value[1])] if value is not None else None


def finite(value):
    return value if math.isfinite(value) else None


def entity(item):
    return {
        "id": str(id(item)),
        "position": vector(item.position),
        "kind": getattr(item, "kind", "spirit"),
        "hp": getattr(item, "hp", 1),
        "max_hp": getattr(item, "max_hp", 1),
        "radius": getattr(item, "radius", 18),
        "shooter": getattr(item, "shooter", False),
        "charge": getattr(item, "charge", 0),
        "aim": vector(getattr(item, "aim", None)),
        "exposed_until": getattr(item, "exposed_until", 0),
        "hit_until": getattr(item, "hit_until", 0),
    }


def snapshot_state(game, camera, tick):
    pred, stamp, _, error, status = camera
    fresh = pred is not None and error is None and 0 <= time.monotonic() - stamp <= 0.7
    objective = (
        f"Clear the wave: {game.stage_spawned}/{game.stage_quota} spawned"
        if game.stage < 2
        else f"Protect the tree: {max(0, math.ceil(35 - (game.elapsed - game.stage_started)))}s"
        if game.stage == 2
        else f"Seal portals: {sum(p.progress >= 1 for p in game.portals)}/3"
        if game.stage == 3
        else f"Guardian: {game.boss_phase}"
    )
    return {
        "tick": tick,
        "state": game.state,
        "elapsed": game.elapsed,
        "mode": game.mode,
        "companion": game.companion,
        "player": vector(game.player),
        "health": game.health,
        "mana": game.mana,
        "score": game.score,
        "best_score": game.best_score,
        "stage": game.stage,
        "stage_name": STAGES[game.stage],
        "objective": objective,
        "tree_health": game.tree_health,
        "enemies": [entity(e) for e in game.enemies],
        "boss": entity(game.boss) if game.boss else None,
        "projectiles": [
            {
                "id": str(id(p)),
                "position": vector(p.position),
                "velocity": vector(p.velocity),
                "radius": p.radius,
            }
            for p in game.projectiles
        ],
        "hostile_orbs": [
            {
                "id": str(id(p)),
                "position": vector(p.position),
                "velocity": vector(p.velocity),
                "radius": p.radius,
            }
            for p in game.hostile_orbs
        ],
        "particles": [
            {
                "position": vector(p.position),
                "color": list(p.color),
                "size": p.size,
                "life": p.life,
                "total_life": p.total_life,
            }
            for p in game.particles[-250:]
        ],
        "rings": [
            {"position": vector(p), "radius": radius, "life": life, "color": list(color)}
            for p, radius, life, color in game.rings
        ],
        "bolts": [
            {"points": [vector(p) for p in points], "life": life} for points, life in game.bolts
        ],
        "portals": [{"position": vector(p.position), "progress": p.progress} for p in game.portals],
        "objects": [
            {
                "id": str(id(o)),
                "position": vector(o.position),
                "kind": o.kind,
                "velocity": vector(o.velocity),
                "held": o is game.held_object,
            }
            for o in game.objects
        ],
        "mana_drops": [{"position": vector(d.position), "life": d.life} for d in game.mana_drops],
        "runes": [{"position": vector(p), "until": until} for p, until in game.runes],
        "combat_popups": [
            {"position": vector(p), "text": text, "life": life, "color": list(color)}
            for p, text, life, color in game.combat_popups
        ],
        "held": game.held_object is not None,
        "cursor": vector(game.cursor) if game.cursor_live else None,
        "shield_until": game.shield_until,
        "perfect_until": game.perfect_until,
        "boss_phase": game.boss_phase,
        "boss_exposed_until": game.boss_exposed_until,
        "safe_x": game.safe_x,
        "storm_strike_at": game.storm_strike_at,
        "cooldowns": {
            s: max(0, base.COOLDOWNS[s] - (game.elapsed - game.last_cast[s])) for s in base.SPELLS
        },
        "costs": base.COSTS,
        "cast_counts": game.cast_counts.copy(),
        "challenges": [vars(item).copy() for item in game.challenges.items],
        "feedback": game.feedback_for(pred)
        if fresh
        else "Keyboard and mouse ready"
        if not error
        else str(error),
        "message": game.message if game.elapsed < game.message_until else "",
        "combo_name": game.combo_name if game.elapsed < game.combo_until else "",
        "upgrades": sorted(game.upgrades),
        "upgrade_options": [
            {"name": name, "description": UPGRADES[name][0], "spell": UPGRADES[name][1]}
            for name in game.upgrade_options
        ],
        "upgrade_index": game.upgrade_index,
        "profile": dict(game.profile),
        "motion_enabled": game.motion_enabled,
        "muted": getattr(game.sound, "muted", True),
        "marked_id": str(id(game.marked)) if game.marked is not None else None,
        "kill_streak": game.kill_streak,
        "parries": game.parries,
        "dodges": game.dodges,
        "next_boss_at": finite(game.next_boss_at),
        "camera": {
            "fresh": fresh,
            "gesture": getattr(pred, "gesture_name", None) if fresh else None,
            "confidence": getattr(pred, "confidence", 0) if fresh else 0,
            "error": error,
            "status": status,
        },
    }


class Bridge:
    def __init__(self):
        self.commands = Queue(maxsize=128)
        self.lock = Lock()
        self.state = b"{}"
        self.camera = None
        self.running = True
        self.axis = 0
        self.axis_until = 0
        self.cursor = None
        self.cursor_until = 0
        self.origin = ""

    def publish(self, game, camera, tick):
        data = json.dumps(
            snapshot_state(game, camera, tick), allow_nan=False, separators=(",", ":")
        ).encode()
        pred, stamp, _, error, _ = camera
        image = (
            getattr(pred, "preview_image", None)
            if pred is not None and not error and 0 <= time.monotonic() - stamp <= 0.7
            else None
        )
        with self.lock:
            self.state = data
            self.camera = image


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, bridge, directory, **kwargs):
        self.bridge = bridge
        super().__init__(*args, directory=directory, **kwargs)

    def setup(self):
        super().setup()
        self.connection.settimeout(2)

    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def do_GET(self):
        if self.headers.get("Host") != self.bridge.origin.removeprefix("http://"):
            self.send_error(403)
            return
        route = self.path.split("?", 1)[0]
        if route in ("/state", "/camera.jpg"):
            with self.bridge.lock:
                data = self.bridge.state if route == "/state" else self.bridge.camera
            if data is None:
                self.send_error(204)
                return
            self.send_response(200)
            self.send_header(
                "Content-Type", "application/json" if route == "/state" else "image/jpeg"
            )
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        # Resolve static paths and disallow traversal/symlinks escaping the web root.
        root = Path(self.directory).resolve()
        target = Path(self.translate_path(self.path)).resolve()
        if not target.is_relative_to(root):
            self.send_error(403)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/input":
            self.send_error(404)
            return
        if self.headers.get("Origin") != self.bridge.origin or self.headers.get(
            "Host"
        ) != self.bridge.origin.removeprefix("http://"):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if (
                not 0 < length <= 4096
                or self.headers.get("Content-Type", "").split(";")[0] != "application/json"
            ):
                self.send_error(400)
                return
            command = json.loads(self.rfile.read(length))
            if not isinstance(command, dict) or not isinstance(command.get("action"), str):
                self.send_error(400)
                return
            self.bridge.commands.put_nowait(command)
        except (ValueError, UnicodeError, TimeoutError):
            self.send_error(400)
            return
        except Full:
            self.send_error(429)
            return
        self.send_response(202)
        self.send_header("Content-Length", "0")
        self.end_headers()


def apply_command(game, bridge, command, now):
    action, value = command.get("action"), command.get("value")
    if action in ("start", "restart"):
        if game.state in ("start", "gameover", "victory", "upgrade", "paused"):
            handle_button(game, "primary")
    elif action in ("pause", "camp", "motion"):
        handle_button(game, action)
    elif action == "mode" and value in ("adventure", "endless"):
        handle_button(game, "mode_" + value)
    elif action == "companion" and value in ("owl", "dragon", "spirit"):
        handle_button(game, "pet_" + value)
    elif action == "upgrade" and isinstance(value, int) and not isinstance(value, bool):
        game.choose_upgrade(value)
    elif action == "spell" and command.get("spell") in base.SPELLS:
        game.cast(command["spell"])
    elif action == "motion_spell" and value in ("sweep", "circle", "charge"):
        game.motion_cast(value)
    elif action == "move" and isinstance(value, (int, float)) and math.isfinite(value):
        bridge.axis = max(-1, min(1, value))
        bridge.axis_until = now + 0.25
    elif action == "cursor":
        x, y = command.get("x"), command.get("y")
        if x is None:
            bridge.cursor = None
            bridge.cursor_until = 0
        elif all(isinstance(v, (int, float)) and math.isfinite(v) for v in (x, y)):
            bridge.cursor = (max(0, min(1, x)), max(0, min(1, y)))
            bridge.cursor_until = now + 0.3
    elif action == "mute" and game.sound is not None:
        game.sound.muted = not game.sound.muted
    elif action == "quit":
        bridge.running = False


def run_meadow(args):
    bridge = Bridge()
    root = base.ROOT / "meadow_web"
    if not (root / "index.html").is_file():
        raise RuntimeError(
            "The meadow_web frontend is missing; use --graphics rooftop for the legacy view."
        )
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Handler, bridge=bridge, directory=str(root))
    )
    server.daemon_threads = True
    bridge.origin = f"http://127.0.0.1:{server.server_port}"
    worker = None
    game = None
    thread = Thread(target=server.serve_forever, daemon=True, name="meadow-http")
    try:
        # No SDL video window: browser WebGL renders the world; mixer remains optional.
        if not args.mute:
            try:
                pygame.mixer.init(44100, -16, 2, 512)
            except pygame.error:
                pass
        sound = base.SoundBank(args.mute)
        game = AdventureGame(
            sound,
            args.seed,
            mode=args.mode,
            companion=args.companion,
            motion=args.motion,
            practice=args.boss_practice,
            profile_path=base.ROOT / "reports" / "adventure_profile.json",
        )
        camera = (None, 0, [], None, "Keyboard-only mode")
        bridge.publish(game, camera, 0)
        thread.start()
        print(f"Meadow game: {bridge.origin}", flush=True)
        if not args.no_browser:
            webbrowser.open(bridge.origin)
        if not args.no_camera:
            worker = base.CameraWorker(args.camera, motion=True)
            worker.start()
        tick = 0
        deadline = time.monotonic()
        while bridge.running:
            now = time.monotonic()
            if now < deadline:
                time.sleep(min(deadline - now, 0.016))
                continue
            deadline = max(deadline + 1 / 60, now - 0.1)
            before = game.state
            for _ in range(128):
                try:
                    command = bridge.commands.get_nowait()
                except Empty:
                    break
                apply_command(game, bridge, command, now)
            if worker and game.state != before:
                worker.reset()
            before = game.state
            if worker:
                camera = worker.snapshot()
                pred, stamp, _, error, _ = camera
                if (
                    pred is not None
                    and error is None
                    and 0 <= now - stamp <= 0.7
                    or now >= bridge.cursor_until
                ):
                    apply_input(game, camera, now)
            pred, stamp, _, error, _ = camera
            fresh = pred is not None and error is None and 0 <= now - stamp <= 0.7
            if (
                bridge.cursor is not None
                and now < bridge.cursor_until
                and not fresh
                and game.state == "playing"
            ):
                # Mouse positions are world-space aim coordinates, without steering the mage.
                x, y = bridge.cursor
                game.cursor = pygame.Vector2(x * base.ARENA_WIDTH, y * base.HEIGHT)
                game.cursor_live = True
                if game.held_object:
                    game.move_target = None
            elif not fresh and now >= bridge.cursor_until:
                game.cursor_live = False
            axis = bridge.axis if now < bridge.axis_until else 0
            game.keyboard_move(axis, 1 / 60)
            game.update(1 / 60)
            if game.state != before:
                if worker:
                    worker.reset()
                if game.state in ("gameover", "victory"):
                    game.record_run()
            tick += 1
            bridge.publish(game, camera, tick)
            if args.max_frames and tick >= args.max_frames:
                break
    finally:
        bridge.running = False
        if worker:
            worker.close()
        if game:
            game.save_profile()
            try:
                report = {
                    "renderer": "browser-webgl",
                    "state": game.state,
                    "mode": game.mode,
                    "stage": game.stage + 1,
                    "score": game.score,
                    "survival_seconds": round(game.elapsed, 2),
                    "upgrades": sorted(game.upgrades),
                    "companion": game.companion,
                    "camera_error": worker.error if worker else None,
                }
                (base.ROOT / "reports" / "game_last_run.json").write_text(
                    json.dumps(report, indent=2) + "\n"
                )
            except OSError as exc:
                print("Could not save run report:", exc)
        if thread.is_alive():
            server.shutdown()
            thread.join(timeout=2)
        server.server_close()
        pygame.mixer.quit()
