@echo off
setlocal
title VetIA - demostracion local
cd /d "%~dp0"
rem Levanta la clinica FICTICIA en esta PC, sin tocar el sistema publicado.
rem Para que el dictado use la IA, crear backend\.env con SOLO estas dos lineas:
rem   DEEPGRAM_API_KEY=...
rem   OPENAI_API_KEY=...
rem Sin ellas todo funciona igual, salvo el dictado por microfono.

set "PGBIN=%USERPROFILE%\pg16\pgsql\bin"
set "PGDATOS=%USERPROFILE%\pg-vetia"
set "DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:54330/vet_demo"
set "AUTH_SECRET=demo-local-secreto-2026"
set "VITE_PROXY_API=http://127.0.0.1:8010"
set "PYTHONIOENCODING=utf-8"

echo [1/4] Base de datos local...
"%PGBIN%\pg_isready.exe" -h 127.0.0.1 -p 54330 >nul 2>&1
if errorlevel 1 "%PGBIN%\pg_ctl.exe" -D "%PGDATOS%" -o "-p 54330 -h 127.0.0.1" -l "%PGDATOS%\servidor.log" -w start
"%PGBIN%\pg_isready.exe" -h 127.0.0.1 -p 54330 >nul 2>&1
if errorlevel 1 (echo ERROR: la base local no arranco. Ver %PGDATOS%\servidor.log & pause & exit /b 1)

echo.
echo Las fechas de los datos parten del dia en que se crean.
choice /C SN /M "[2/4] Crear datos nuevos con la fecha de hoy (borra lo probado antes)"
if errorlevel 2 goto servidores
backend\venv\Scripts\python.exe backend\scripts\sembrar_demo.py --url "%DATABASE_URL%"
if errorlevel 1 (echo ERROR: no se pudieron crear los datos & pause & exit /b 1)

:servidores
echo [3/4] Servidor...
start "VetIA - servidor" /min cmd /k "cd backend && venv\Scripts\python.exe -m uvicorn main:app --port 8010"
echo [4/4] Pantallas...
if not exist frontend\dist\index.html call npm --prefix frontend run build
start "VetIA - pantallas" /min cmd /k "cd frontend && npx vite preview --port 5181 --strictPort"

echo Esperando a que responda...
for /l %%i in (1,1,40) do (
  curl -s -f -o nul http://localhost:5181/api/health && goto listo
  ping -n 2 127.0.0.1 >nul
)
echo ERROR: no respondio. Revisar las dos ventanas minimizadas. & pause & exit /b 1

:listo
start "" http://localhost:5181
echo.
echo  LISTO: http://localhost:5181
echo    Recepcion:    demo_admin / demo1234
echo    Veterinario:  demo_vet   / demo1234
echo  Para apagar: cerrar las dos ventanas minimizadas.
pause
