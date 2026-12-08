@echo off
setlocal
title PBL5 - Tram van hanh
if not exist "%~dp0.venv-inspection\Scripts\python.exe" (
  echo Can cai moi truong .venv-inspection theo docs\INSPECTION_STATION.md.
  pause
  exit /b 1
)
rem The Start Menu shortcut preserves the client's installation path and working directory.
powershell.exe -NoProfile -Command "if (-not (Get-Process -Name droidcam -ErrorAction SilentlyContinue)) { $menus = [Environment]::GetFolderPath('CommonPrograms'), [Environment]::GetFolderPath('Programs'); $link = Get-ChildItem -LiteralPath $menus -Filter 'DroidCam Client.lnk' -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1; if ($link) { Start-Process -FilePath $link.FullName -WindowStyle Minimized } }"
call "%~dp0scripts\windows\DirectSorting.cmd" %*
exit /b %errorlevel%
