#!/bin/sh
# Starts a built game for a while and checks that it loaded its scene and was still running:
#     sh Tools/Release/smoke_test.sh "<the game's _Release folder>" [seconds]
# (Linux: run it under xvfb-run, software OpenGL is enough)
game="$1"; seconds="${2:-45}"
exe="$(find "$game" -type f -perm -u+x ! -name '*.sh' ! -name '*.py' \( -path '*/Contents/MacOS/*' -o ! -path '*.app/*' \) | grep -v '/res/' | grep -v '/Tools/' | head -n 1)"
[ -n "$exe" ] || { echo "No executable in '$game'"; exit 1; }
echo "Starting '$exe' for $seconds s"
dir="$(dirname "$exe")"
# (exec: the background job is the game itself, so it is stopped by its id and nothing else is)
( cd "$dir" && SUNTA_MUTE=1 exec "./$(basename "$exe")" > smoke_output.txt 2>&1 ) &
pid=$!
sleep "$seconds"
if kill -0 "$pid" 2>/dev/null; then alive=1; else alive=0; fi
kill "$pid" 2>/dev/null; sleep 2; kill -9 "$pid" 2>/dev/null
log="$(ls "$dir"/*.log 2>/dev/null | head -n 1)"
echo "--- the game's log (last lines) ---"; [ -n "$log" ] && tail -n 15 "$log"; tail -n 5 "$dir/smoke_output.txt" 2>/dev/null
loaded=0; [ -n "$log" ] && grep -q "Successfully loaded Scene" "$log" && loaded=1
rm -f "$dir"/*.log "$dir/smoke_output.txt"
if [ "$alive" = 1 ] && [ "$loaded" = 1 ]; then echo "SMOKE_OK: the scene loaded and the game ran $seconds s"; exit 0; fi
echo "SMOKE_FAILED: running=$alive scene_loaded=$loaded"; exit 1
