@echo off
cd /d "%~dp0"
echo Starting Hostel & Daily Student Life Hub on http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
"C:\Users\hp\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
