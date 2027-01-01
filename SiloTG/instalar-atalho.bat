@echo off
rem Cria os atalhos do SiloTG na Area de Trabalho e no Menu Iniciar.
setlocal
cd /d "%~dp0"
if errorlevel 1 goto falha
rem Caminhos vao por variaveis de ambiente, para aceitar espacos e apostrofos.
set "SILOTG_DIR=%CD%"

if not exist "iniciar.bat" goto incompleto
if not exist "icones\silotg.ico" goto incompleto

powershell -NoProfile -Command "$ErrorActionPreference = 'Stop'; $s = New-Object -ComObject WScript.Shell; foreach ($p in 'Desktop', 'Programs') { $a = $s.CreateShortcut((Join-Path ([Environment]::GetFolderPath($p)) 'SiloTG.lnk')); $a.TargetPath = Join-Path $env:SILOTG_DIR 'iniciar.bat'; $a.WorkingDirectory = $env:SILOTG_DIR; $a.IconLocation = (Join-Path $env:SILOTG_DIR 'icones\silotg.ico') + ',0'; $a.Save() }"
if errorlevel 1 goto falha

echo Atalho SiloTG criado na Area de Trabalho e no Menu Iniciar.
echo Se mover a pasta do SiloTG, rode este arquivo novamente.
pause
exit /b 0

:incompleto
echo ERRO: extraia o ZIP inteiro antes de instalar o atalho.
:falha
echo ERRO: nao foi possivel criar o atalho.
pause
exit /b 1
