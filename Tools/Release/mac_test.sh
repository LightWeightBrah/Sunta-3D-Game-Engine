#!/bin/bash
# Test the app as shipped on a Mac with a running WindowServer.
set -eu
game=$1
name=$(basename "$game" _Release)
exe="$game/$name.app/Contents/MacOS/$name"
out=$(mktemp -d)
printf '0.3 shot start\n1.5 quit\n' > "$out/input.txt"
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
SUNTA_MUTE=1 SUNTA_FIXED_DT=0.0333 SUNTA_INPUT_SCRIPT="$out/input.txt" SUNTA_TEST_OUT="$out" "$exe" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; tail -10 "$exe.log" || true; rm -rf "$out"' EXIT
visible=0
for i in {1..1800}; do
    kill -0 "$pid" 2>/dev/null || break
    if grep -q 'Fatal error:' "$exe.log" 2>/dev/null; then exit 1; fi
    if [[ -s "$out/start.png" && $visible == 0 ]]; then
        if "$out/visible" "$pid"; then visible=1; fi
    fi
    sleep 0.1
done
if kill -0 "$pid" 2>/dev/null; then exit 1; fi
wait "$pid"
[[ $visible == 1 && -s "$out/start.png" ]]
grep -q 'Successfully loaded Scene' "$exe.log"
echo "Verified $name on screen"
