@echo off
cd /d "%~dp0"
echo Verificando reconhecimento de voz (faster-whisper)...
".venv\Scripts\python.exe" -c "import faster_whisper" 2>nul || ".venv\Scripts\python.exe" -m pip install faster-whisper
echo Abrindo o ULTRON...
".venv\Scripts\python.exe" main.py
pause
