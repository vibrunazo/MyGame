@echo off
rem Straight into the second boss's room, past the menu: floor 2 of a new run (a new seed each time).
rem It runs the packaged game, as Play.bat does. Other arguments pass through: PlayBoss2.bat -Seed=6032
call "%~dp0Play.bat" /Game/Maps/LevelPersistent -Floor=2 -Room=boss %*
