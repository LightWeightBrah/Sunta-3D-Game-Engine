#!/bin/sh
# Downloads the film and the song this game uses (somebody else's work, so not included) and cuts them for the game.
# Needs Python 3.10+ and an internet connection; the first time takes 10-20 minutes. Run: sh get_film_and_music.sh
here="$(cd "$(dirname "$0")" && pwd)"
app="$(ls -d "$here"/*.app 2>/dev/null | head -n 1)"
if [ -n "$app" ]; then res="$app/Contents/MacOS/res/Game"; else res="$here/res/Game"; fi
sh "$here/Tools/get_film_media.sh" "$res"
