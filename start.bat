@echo off
chcp 65001 >nul
echo ================================
echo TaskFlow 团队任务管理
echo ================================
echo.

cd /d %~dp0

echo [1/3] 启动后端...
cd backend
if not exist .venv (
    python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -r requirements.txt -q
start "Backend" cmd /c "python main.py"
cd ..

echo [2/3] 启动前端...
timeout /t 2 >nul
start "" http://localhost:8020
cd frontend
start "Frontend" cmd /c "npx serve -l 3000"
cd ..

echo.
echo ================================
echo 后端: http://localhost:8020
echo 前端: http://localhost:3000
echo API文档: http://localhost:8020/docs
echo ================================
echo 按任意键退出...
pause >nul
