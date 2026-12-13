@echo off
cd /d "%~dp0"
echo === Teste do avatar realista (pode levar varios minutos na primeira vez) ===
if not exist ".venv-avatar\Scripts\python.exe" py -3.12 -m venv .venv-avatar
set "PY=%~dp0.venv-avatar\Scripts\python.exe"
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install "ampixa-talkinghead @ git+https://github.com/Ampixa/talkinghead.git@973b8d41c6bdc8f464608cd76da53d8da4c2dbbe" coloredlogs sympy
"%PY%" -m pip install --no-deps --target .ort-directml onnxruntime-directml==1.24.4
set "PYTHONPATH=%~dp0.ort-directml"
"%PY%" teste_avatar.py
pause
