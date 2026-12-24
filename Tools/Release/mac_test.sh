#!/bin/bash
# Test the app as shipped on a Mac with a running WindowServer.
set -eu
game=$(cd "$1" && pwd)
name=$(basename "$game" _Release)
exe="$game/$name.app/Contents/MacOS/$name"
set --
if [[ $name == SuntaEngine ]]; then
    name=SuntaEditor
    exe="$game/$name"
    set -- "$game/Projects/ScrapSouls"
    test -x "$game/SuntaRuntime"
    test -f "$1/res/InputBindings.json"
    test -f "$game/res/Sunta/Samples/sunta_court_guard/sunta_court_guard.gltf"
    test -f "$game/res/Sunta/Samples/sunta_hollow_guard/sunta_hollow_guard.gltf"
else
    test -f "$(dirname "$exe")/res/Game/InputBindings.json"
fi
out=$(mktemp -d)
# Software OpenGL can take over a minute per frame. Capture the first frame
# after the three loading frames, then let the next update present it and quit.
printf '0.12 shot start\n0.15 quit\n' > "$out/input.txt"
cat > "$out/visible.swift" <<'SWIFT'
import CoreGraphics
import Foundation
let pid = Int(CommandLine.arguments[1])!
let windows = CGWindowListCopyWindowInfo(.optionOnScreenOnly, kCGNullWindowID) as! [[String:Any]]
let shown = windows.contains { w in
    guard w[kCGWindowOwnerPID as String] as? Int == pid,
          let bounds = w[kCGWindowBounds as String] as? [String:Any] else { return false }
    return (bounds["Width"] as? Double ?? 0) > 100 && (bounds["Height"] as? Double ?? 0) > 100
        && (w[kCGWindowAlpha as String] as? Double ?? 0) > 0
}
exit(shown ? 0 : 1)
SWIFT
swiftc "$out/visible.swift" -o "$out/visible"
unset SUNTA_BACKGROUND
SUNTA_MUTE=1 SUNTA_FIXED_DT=0.0333 SUNTA_INPUT_SCRIPT="$out/input.txt" SUNTA_TEST_OUT="$out" "$exe" "$@" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; tail -10 "$exe.log" || true; rm -rf "$out"' EXIT
visible=0
deadline=$((SECONDS + 900))
while (( SECONDS < deadline )); do
    kill -0 "$pid" 2>/dev/null || break
    if grep -q 'Fatal error:' "$exe.log" 2>/dev/null; then exit 1; fi
    if [[ $visible == 0 ]]; then
        if "$out/visible" "$pid"; then
            visible=1
            echo "WindowServer reports a visible window for $name"
        fi
    fi
    sleep 0.5
done
if kill -0 "$pid" 2>/dev/null; then echo "Timed out waiting for $name (visible=$visible)"; exit 1; fi
wait "$pid"
[[ $visible == 1 && -s "$out/start.png" ]]
grep -q 'Successfully loaded Scene' "$exe.log"
sips -g pixelWidth -g pixelHeight "$out/start.png"
if [[ -n ${RUNNER_TEMP:-} ]]; then
    mkdir -p "$RUNNER_TEMP/sunta-frames"
    cp "$out/start.png" "$RUNNER_TEMP/sunta-frames/$name.png"
fi
echo "Verified $name on screen"
