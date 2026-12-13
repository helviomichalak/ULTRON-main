@echo off
cd /d "%~dp0"
echo === Compilando o Sahrah (20 a 40 minutos na primeira vez) ===
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Nao achei o ambiente .venv do ULTRON nesta pasta.
  pause
  exit /b 1
)
"%PY%" -m pip install --upgrade "pyinstaller>=6.6" pyinstaller-hooks-contrib
powershell -NoProfile -ExecutionPolicy Bypass -Command "& '%PY%' -m PyInstaller --noconfirm --clean Sahrah.spec 2>&1 | ForEach-Object { \"$_\" } | Tee-Object -FilePath compilar_sahrah.log; exit $LASTEXITCODE"
if errorlevel 1 (
  echo.
  echo A compilacao falhou. O registro completo esta em compilar_sahrah.log
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=New-Object -ComObject WScript.Shell; $t='%~dp0dist\Sahrah\Sahrah.exe'; foreach($p in @([Environment]::GetFolderPath('Desktop'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'))){ $l=$s.CreateShortcut((Join-Path $p 'Sahrah.lnk')); $l.TargetPath=$t; $l.WorkingDirectory=(Split-Path $t); $l.IconLocation=$t+',0'; $l.Save() }"
echo.
echo Pronto: dist\Sahrah\Sahrah.exe
echo Atalhos "Sahrah" criados na Area de Trabalho e no Menu Iniciar.
echo Se o app nao abrir, rode dist\Sahrah\Sahrah-diagnostico.exe para ver o erro.
pause
