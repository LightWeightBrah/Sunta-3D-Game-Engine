@echo off
rem Downloads the film and the song this game uses (somebody else's work, so not included) and cuts them for the game.
rem Needs Python 3.10+ (python.org, tick "Add python.exe to PATH") and an internet connection; the first time takes 10-20 minutes.
call "%~dp0Tools\get_film_media.bat" "%~dp0res\Game"
