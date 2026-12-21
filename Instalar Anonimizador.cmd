@echo off
rem Anonimizador: instalador para Windows (doble clic).
rem Autor: Fernando Jesus Hernandez Ruiz, Tecnico de Administracion General, Ayuntamiento de Benalmadena.
if not exist "%~dp0instalar.ps1" (
  echo.
  echo  Primero descomprime el ZIP completo: clic derecho, "Extraer todo".
  echo  Despues abre "Instalar Anonimizador.cmd" desde la carpeta extraida.
  echo.
  pause
  exit /b 1
)
start "" /wait powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0instalar.ps1"
if errorlevel 1 (
  echo No se pudo iniciar el instalador. Consulta la politica de PowerShell con Informatica.
  pause
  exit /b 1
)
