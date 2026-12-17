@echo off
rem Gets the film's videos, soundtrack and voices for "Strongest in History Vs Today" (see fetch_film_assets.py)
rem Double click it, or let the editor run it (an optional argument: the resources folder to write into, see fetch_film_assets.py): the Python tools go into Tools\.film_venv, the downloads into Tools\.film_cache
setlocal
cd /d "%~dp0"

set PYTHON=
where py >nul 2>nul && set PYTHON=py -3
if "%PYTHON%"=="" where python >nul 2>nul && set PYTHON=python
if "%PYTHON%"=="" (
	echo Python 3.10 or newer is needed: https://www.python.org/downloads/  ^(tick "Add python.exe to PATH"^)
	echo Then run this file again.
	pause
	exit /b 1
)

if not exist ".film_venv\Scripts\python.exe" (
	echo Making the Python tools folder Tools\.film_venv ...
	%PYTHON% -m venv .film_venv || goto failed
)

echo Installing the tools (yt-dlp, ffmpeg, Demucs) - the first time takes a while ...
".film_venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade -r requirements_film.txt || goto failed

if "%~1"=="" (
	".film_venv\Scripts\python.exe" fetch_film_assets.py || goto failed
) else (
	".film_venv\Scripts\python.exe" fetch_film_assets.py --res "%~1" || goto failed
)

echo.
echo Done: the film's videos, music and voices are in res\. Restart the game or press Play again.
pause
exit /b 0

:failed
echo.
echo Something went wrong (see above). An internet connection is needed; run this file again to retry.
pause
exit /b 1
