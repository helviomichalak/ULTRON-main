@echo off
cd /d "%~dp0"
echo === Gerando os clipes do avatar (alguns minutos) ===
if not exist ".venv-avatar\Scripts\python.exe" (
  echo Rode antes o "Testar avatar.bat" para instalar o modelo.
  pause
  exit /b 1
)
set "PY=%~dp0.venv-avatar\Scripts\python.exe"
"%PY%" -m pip install -q edge-tts
set "PYTHONPATH=%~dp0.ort-directml"
"%PY%" gerar_clipes.py
echo.
echo Resultado em resultado_clipes.txt
pause
