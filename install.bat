@echo off
rem ClassToolbox one-click installer entry (no Python needed).
rem All real logic lives in installer.ps1 (UTF-8 safe).
rem Double-click this file to install; desktop shortcut will be created.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer.ps1"
