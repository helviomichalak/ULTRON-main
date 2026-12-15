@echo off
setlocal
cd /d "%~dp0"
echo === Compilando o Sahrah (20 a 40 minutos na primeira vez) ===
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Nao achei o ambiente .venv do ULTRON nesta pasta.
  pause
  exit /b 1
)

REM O .exe em uso fica travado e a copia final falha no meio.
tasklist /FI "IMAGENAME eq Sahrah.exe" 2>nul | find /I "Sahrah.exe" >nul
if not errorlevel 1 (
  echo Feche o Sahrah antes de compilar: ha uma instancia aberta.
  pause
  exit /b 1
)

REM Duas compilacoes ao mesmo tempo destroem o build das duas: elas usam o
REM mesmo cache do PyInstaller com --clean e o mesmo compilar_sahrah.log, e a
REM primeira morre calada no meio (aconteceu em 13/12, com dois builds a 4
REM minutos de distancia). Um build so terminou quando o outro foi fechado.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Get-CimInstance Win32_Process -Filter 'Name=''python.exe''' | Where-Object { $_.CommandLine -like '*PyInstaller*Sahrah.spec*' } | Select-Object -First 1; if ($p) { Write-Host ('Ja existe uma compilacao em andamento (PID ' + $p.ProcessId + ').'); exit 1 } else { exit 0 }"
if errorlevel 1 (
  echo Espere terminar, ou feche a janela dela, antes de compilar de novo.
  pause
  exit /b 1
)

"%PY%" -m pip install --upgrade "pyinstaller>=6.6" pyinstaller-hooks-contrib

echo.
echo === Compilando em dist_stage ===
echo (a pasta dist\Sahrah pode estar travada por outro programa; por isso o
echo  PyInstaller escreve primeiro em dist_stage e so depois os arquivos sao
echo  copiados para o lugar final)
echo.
REM O progresso do PyInstaller vai para o stderr, e o PowerShell transforma a
REM primeira linha disso em "NativeCommandError" vermelho, que NAO significa
REM falha. O ForEach-Object converte cada linha em texto antes do Tee, entao o
REM log e a tela ficam legiveis e $LASTEXITCODE continua sendo o do PyInstaller.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Continue'; & '%PY%' -m PyInstaller --noconfirm --clean --distpath 'dist_stage' Sahrah.spec 2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath compilar_sahrah.log; exit $LASTEXITCODE"
if errorlevel 1 (
  echo.
  echo A compilacao falhou. O registro completo esta em compilar_sahrah.log
  pause
  exit /b 1
)

if not exist "dist_stage\Sahrah\Sahrah.exe" (
  echo.
  echo A compilacao terminou mas dist_stage\Sahrah\Sahrah.exe nao existe.
  echo O registro esta em compilar_sahrah.log
  pause
  exit /b 1
)

echo.
echo === Copiando os arquivos para dist\Sahrah ===
if not exist "dist\Sahrah" md "dist\Sahrah"
REM /R:2 /W:2: com o Sahrah aberto o .exe fica travado e o padrao do robocopy
REM (1 milhao de tentativas, 30s cada) pendura a janela em vez de falhar. Assim
REM ele desiste em segundos e a mensagem abaixo aparece.
robocopy "dist_stage\Sahrah" "dist\Sahrah" /E /IS /IT /NFL /NDL /NJH /NJS /NP /R:2 /W:2 >nul
if errorlevel 8 (
  echo.
  echo Falha ao copiar para dist\Sahrah. Se algum programa esta usando a pasta,
  echo feche-o e rode de novo. O build valido continua em dist_stage\Sahrah.
  pause
  exit /b 1
)

if not exist "dist\Sahrah\Sahrah.exe" (
  echo.
  echo A copia terminou mas dist\Sahrah\Sahrah.exe nao apareceu.
  echo O build valido continua em dist_stage\Sahrah.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=New-Object -ComObject WScript.Shell; $t='%~dp0dist\Sahrah\Sahrah.exe'; foreach($p in @([Environment]::GetFolderPath('Desktop'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'))){ $l=$s.CreateShortcut((Join-Path $p 'Sahrah.lnk')); $l.TargetPath=$t; $l.WorkingDirectory=(Split-Path $t); $l.IconLocation=$t+',0'; $l.Save() }"
echo.
echo Pronto: dist\Sahrah\Sahrah.exe
echo Atalhos "Sahrah" criados na Area de Trabalho e no Menu Iniciar.
echo Se o app nao abrir, rode dist\Sahrah\Sahrah-diagnostico.exe para ver o erro.
pause
