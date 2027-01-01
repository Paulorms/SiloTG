@echo off
rem Prepara o ambiente (.venv + dependencias) e abre a interface grafica do SiloTG.
setlocal
cd /d "%~dp0"
if errorlevel 1 goto erro_pasta

set "VPY=.venv\Scripts\python.exe"
set "TESTE=import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 10) else 1)"

if not exist "%VPY%" goto criar
"%VPY%" -c "%TESTE%" >nul 2>&1
if errorlevel 1 goto criar
goto dependencias

:criar
set "BASE=py -3"
call %BASE% -c "%TESTE%" >nul 2>&1
if not errorlevel 1 goto criar_venv
set "BASE=python"
call %BASE% -c "%TESTE%" >nul 2>&1
if errorlevel 1 goto sem_python

:criar_venv
echo Criando o ambiente virtual .venv...
call %BASE% -m venv --clear .venv
if errorlevel 1 goto erro_venv

:dependencias
"%VPY%" -c "import hashlib, pathlib, sys, telethon; m = pathlib.Path('.venv/.silotg-requirements'); h = hashlib.sha256(open('requirements.txt','rb').read()).hexdigest(); sys.exit(0 if telethon.__version__.startswith('1.') and m.is_file() and m.read_text().strip() == h else 1)" >nul 2>&1
if not errorlevel 1 goto abrir

echo Instalando/atualizando dependencias...
"%VPY%" -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto so_telethon
"%VPY%" -c "import hashlib, pathlib; pathlib.Path('.venv/.silotg-requirements').write_text(hashlib.sha256(open('requirements.txt','rb').read()).hexdigest())"
goto abrir

:so_telethon
rem cryptg e so aceleracao: sem ele o programa funciona, porem mais lento.
echo Falha na instalacao completa; tentando apenas o Telethon...
"%VPY%" -m pip install --upgrade "Telethon>=1.36,<2.0"
"%VPY%" -c "import sys, telethon; sys.exit(0 if telethon.__version__.startswith('1.') else 1)" >nul 2>&1
if errorlevel 1 goto erro_dependencias
echo AVISO: downloads podem ficar lentos sem o cryptg.

:abrir
"%VPY%" silotg.py
if errorlevel 1 goto erro_execucao
exit /b 0

:sem_python
echo ERRO: e necessario Python 3.10 ou superior com Tkinter.
echo Instale pelo python.org marcando "tcl/tk and IDLE" e "Add python.exe to PATH".
goto falha
:erro_pasta
echo ERRO: nao foi possivel abrir a pasta do SiloTG. Copie-a para uma pasta local.
goto falha
:erro_venv
echo ERRO: nao foi possivel criar a .venv.
goto falha
:erro_dependencias
echo ERRO: nao foi possivel instalar as dependencias. Verifique a internet.
goto falha
:erro_execucao
echo ERRO: o SiloTG foi encerrado com falha. Veja a mensagem acima.
:falha
pause
exit /b 1
