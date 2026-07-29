@echo off
title RAG Knowledge Base System

echo ============================================
echo    RAG Enterprise Q&A System
echo ============================================
echo.

cd /d "%~dp0"

echo [1/2] Starting backend (port 8000)...
start "RAG-Backend" cmd /k "set PYTHONPATH=backend && venv\Scripts\python.exe -X utf8 -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

echo Waiting for backend to start (10s)...
timeout /t 10 /nobreak

echo.
echo [2/2] Starting frontend (port 5173)...
cd frontend
start "RAG-Frontend" cmd /k "npx vite --host 0.0.0.0 --port 5173"
cd ..

echo Waiting for frontend to start (5s)...
timeout /t 5 /nobreak

echo.
echo ============================================
echo   System ready!
echo.
echo   Frontend : http://localhost:5173
echo   API Docs : http://localhost:8000/docs
echo.
echo   Admin    : admin / 123456
echo   Demo     : demo / demo123
echo ============================================
echo.
echo Press any key to open browser...
pause >nul
start http://localhost:5173
