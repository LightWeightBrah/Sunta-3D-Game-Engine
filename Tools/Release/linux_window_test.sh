#!/usr/bin/env bash
# Usage: bash Tools/Release/linux_window_test.sh /path/to/SuntaEngine /path/to/*_Release
# Ubuntu: sudo apt install xvfb xauth x11-utils weston libgl1-mesa-dri libgtk-3-0
set -euo pipefail
if (( $# == 0 )); then echo "Pass at least one extracted game directory" >&2; exit 2; fi
if [[ ${1:-} != --virtual-display ]]; then
    exec xvfb-run -a -s "-screen 0 1280x720x24" bash "$0" --virtual-display "$@"
fi
shift
scratch=$(mktemp -d)
export XDG_RUNTIME_DIR="$scratch" LIBGL_ALWAYS_SOFTWARE=1 SUNTA_MUTE=1 SUNTA_FIXED_DT=0.0333
unset SUNTA_BACKGROUND WAYLAND_SOCKET WAYLAND_DISPLAY
# Nested Weston provides a virtual keyboard and pointer. No windows reach the user's desktop.
weston --backend=x11-backend.so --use-pixman --width=960 --height=540 \
    --socket=sunta-test --idle-time=0 --no-config >"$scratch/weston.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true; rm -rf "$scratch"' EXIT
for i in {1..100}; do
    [[ -S "$scratch/sunta-test" ]] && break
    sleep .1
done
[[ -S "$scratch/sunta-test" ]] || { cat "$scratch/weston.log"; exit 1; }

for game in "$@"; do
    name=$(basename "$game" _Release)
    exe="$(realpath "$game")/$name"
    args=()
    if [[ $name == SuntaEngine ]]; then
        # Keep editor logs and project state out of the release archive.
        cp -a "$game" "$scratch/SuntaEngine"
        name="Sunta Editor"
        exe="$scratch/SuntaEngine/SuntaEditor"
        args=("$scratch/SuntaEngine/Projects/ScrapSouls")
    fi
    [[ -x "$exe" ]] || { echo "Missing executable: $exe"; exit 1; }
    for backend in Wayland X11; do
        echo "Checking $name on $backend"
        out=$(mktemp -d "$scratch/game.XXXXXX")
        printf '0.3 shot start\n0.5 quit\n' >"$out/input.txt"
        (
            cd "$out"
            if [[ $backend == Wayland ]]; then
                export WAYLAND_DISPLAY=sunta-test XDG_SESSION_TYPE=wayland WAYLAND_DEBUG=client
                unset DISPLAY
            else
                export XDG_SESSION_TYPE=x11
            fi
            export SUNTA_INPUT_SCRIPT="$out/input.txt" SUNTA_TEST_OUT="$out"
            exec timeout -k 5 240 "$exe" "${args[@]}"
        ) >"$out/stdout" 2>"$out/trace" &
        pid=$!
        shown=0
        while kill -0 "$pid" 2>/dev/null; do
            if [[ -s "$out/start.png" ]]; then
                if [[ $backend == X11 && $shown == 0 ]]; then
                    xwininfo -root -tree >"$out/tree"
                    id=$(awk -v title="$name" 'index($0,title) {print $1; exit}' "$out/tree")
                    if [[ -n $id ]] && xwininfo -id "$id" >"$out/info" 2>/dev/null &&
                        grep -q IsViewable "$out/info"; then shown=1; fi
                fi
                if [[ -n ${SUNTA_PROOF_DIR:-} && ! -f "$out/captured" ]]; then
                    mkdir -p "$SUNTA_PROOF_DIR"
                    import -window root -resize 640x360 "$SUNTA_PROOF_DIR/$name-$backend.png"
                    touch "$out/captured"
                fi
            fi
            sleep .1
        done
        status=0
        wait "$pid" || status=$?
        if [[ $backend == Wayland ]] && awk '
            /xdg_toplevel[@#][0-9]+\.configure\(/ { configured=1 }
            configured && /wl_surface[@#][0-9]+\.attach\(wl_buffer/ { attached=1 }
            attached && /wl_surface[@#][0-9]+\.commit\(/ { presented=1 }
            END { exit !presented }
        ' "$out/trace"; then shown=1; fi
        if [[ $status != 0 || $shown != 1 || ! -s "$out/start.png" ]] ||
            ! grep -q 'Successfully loaded Scene' "$exe.log"; then
            tail -8 "$exe.log" || true
            tail -8 "$out/trace"
            if [[ $backend == X11 ]]; then cat "$out/tree" "$out/info" || true; fi
            echo "FAILED: exit=$status shown=$shown"
            exit 1
        fi
        echo "PASS: $name ($backend), visible window, scene loaded, frame rendered, clean exit"
    done
done
