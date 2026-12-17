#!/bin/sh
# Puts the film downloader of "Strongest in History Vs Today" into a built copy of the game (the film and the song are
# somebody else's work, so a release has none of them; the player gets them with one click):
#     sh Tools/Release/add_film_downloader.sh "<the game's _Release folder>"
set -e
game="$1"
tools="Projects/StrongestInHistoryVsToday/Tools"
# (no film files in a release, even when the folder was built from a copy that has them)
find "$game" \( -path "*/res/Game/Videos/*.mpg" -o -path "*/res/Game/Sounds/Film/*" -o -path "*/res/Game/Sounds/Voice/*" \) -type f -delete
mkdir -p "$game/Tools"
cp "$tools/fetch_film_assets.py" "$tools/requirements_film.txt" "$tools/get_film_media.bat" "$tools/get_film_media.sh" "$game/Tools/"
cp "$tools/release/get_film_and_music.bat" "$game/Get film and music.bat"
cp "$tools/release/get_film_and_music.sh" "$game/get_film_and_music.sh"
chmod +x "$game/get_film_and_music.sh" "$game/Tools/get_film_media.sh"
