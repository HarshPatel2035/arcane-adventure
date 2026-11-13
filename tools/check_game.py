#!/usr/bin/env python3
"""Run the game's headless regression suite; suitable for an opt-in local hook.

This command does not install hooks, change Git configuration, start the webcam,
or alter model/training files. Run with the project's virtual environment.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=300, help="Maximum test seconds (default: 300)")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    interpreter = ROOT / ".venv" / "bin" / "python"
    if not interpreter.is_file():
        interpreter = Path(sys.executable)
    env = os.environ.copy()
    env.update(
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
    )
    print("Checking Arcane Adventure: headless regression suite", flush=True)
    with tempfile.TemporaryDirectory(prefix="arcane-check-") as temp:
        env["MPLCONFIGDIR"] = temp
        try:
            result = subprocess.run(
                [str(interpreter), "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                cwd=ROOT,
                env=env,
                timeout=args.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            print(f"Game checks exceeded {args.timeout} seconds.", file=sys.stderr)
            return 124
        except OSError as exc:
            print(f"Could not start game checks: {exc}", file=sys.stderr)
            return 1
    return result.returncode if result.returncode >= 0 else 128 - result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
