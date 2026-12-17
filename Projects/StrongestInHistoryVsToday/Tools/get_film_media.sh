#!/bin/sh
# Gets the film's videos, soundtrack and voices for "Strongest in History Vs Today" (see fetch_film_assets.py)
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python 3.10 or newer is needed: https://www.python.org/downloads/"; exit 1; }
[ -x .film_venv/bin/python ] || python3 -m venv .film_venv
.film_venv/bin/python -m pip install --disable-pip-version-check -q --upgrade -r requirements_film.txt
if [ -n "$1" ]; then .film_venv/bin/python fetch_film_assets.py --res "$1"; else .film_venv/bin/python fetch_film_assets.py; fi
echo "Done: the film's videos, music and voices are in res/."
