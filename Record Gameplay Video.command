#!/bin/zsh
# Launch the game at a fixed screen position and record just its window.
# Usage: double-click (60 seconds), or run with a length: ./Record\ Gameplay\ Video.command 90
# Needs Terminal to have Camera and Screen Recording permission (System Settings >
# Privacy & Security). No microphone audio is recorded.
cd -- "${0:A:h}" || exit 1
seconds=${1:-60}
mkdir -p recordings
out="recordings/gameplay-$(date +%Y-%m-%d-%H%M%S).mov"

# Window content lands at exactly this point position (verified with SDL), centered
# on a 1470x956 screen; the recording rectangle below matches it.
x=95 y=118
SDL_VIDEO_WINDOW_POS="$x,$y" .venv/bin/python arcane_adventure.py 2>/dev/null &
game=$!

print "Starting the game and camera..."
sleep 8
if ! kill -0 $game 2>/dev/null; then
    read "reply?The game closed before recording started. Press Enter to close..."
    exit 1
fi
print "Choose your settings at camp. Recording starts in:"
for n in 3 2 1; do print "  $n"; sleep 1; done
print "RECORDING for $seconds seconds - keep the game window open and in front."
screencapture -v -x -V$seconds -R$x,$y,1280,720 "$out"
status=$?
if [[ ! -s "$out" ]]; then
    print "\nNo video was saved (screencapture exit code $status)."
    print "Check System Settings > Privacy & Security > Screen & System Audio Recording:"
    print "Terminal must be ON, then quit Terminal (Cmd+Q) and try again."
    wait $game
    read "reply?Press Enter to close..."
    exit 1
fi
print "\nSaved: $out"
print "Trim it in QuickTime Player with Edit > Trim (Cmd+T)."
open -R "$out"
wait $game
