@echo off
cd /d %~dp0backend
if not exist .env copy .env.example .env
echo Starting UFDR Sentinel backend on http://127.0.0.1:8000
echo No default admin password is shipped. Read backend\data\initial_admin_credentials.txt after first start.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
