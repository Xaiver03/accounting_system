@echo off
chcp 65001 >nul
title 智能记账系统 - 启动脚本

echo ======================================
echo    智能记账系统 - 启动脚本
echo ======================================
echo.

REM 检查Python环境
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到Python，请先安装Python 3.9+
    pause
    exit /b 1
)

echo [√] Python环境检查通过

REM 检查依赖
echo [检查] 正在检查依赖包...
python -c "import streamlit" >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 缺少必要的依赖包，请先运行: pip install -r requirements.txt
    pause
    exit /b 1
)
echo [√] 依赖包检查通过
echo.

REM 启动选项
echo 请选择启动方式：
echo 1) 启动后端服务 (FastAPI)
echo 2) 启动前端界面 (Streamlit)
echo 3) 同时启动前后端 (推荐)
echo 4) 停止所有服务
echo.

set /p choice="请输入选项 [1-4]: "

if "%choice%"=="1" goto start_backend
if "%choice%"=="2" goto start_frontend
if "%choice%"=="3" goto start_all
if "%choice%"=="4" goto stop_all
goto invalid_choice

:start_backend
echo [启动] 正在启动后端服务...
echo 后端服务地址: http://localhost:8000
echo API文档地址: http://localhost:8000/docs
echo.
python -m src.main
goto end

:start_frontend
echo [启动] 正在启动前端界面...
echo 前端界面地址: http://localhost:8501
echo.
streamlit run app.py
goto end

:start_all
echo [启动] 正在同时启动前后端服务...
echo.

REM 创建日志目录
if not exist logs mkdir logs

REM 启动后端（后台运行）
echo [启动] 启动后端服务...
start /B python -m src.main > logs\backend.log 2>&1

REM 等待后端启动
timeout /t 5 /nobreak >nul

REM 检查后端是否启动成功
curl -s http://localhost:8000/health >nul 2>&1
if %errorlevel% equ 0 (
    echo [√] 后端服务启动成功
) else (
    echo [×] 后端服务启动失败，请查看日志: logs\backend.log
    taskkill /F /IM python.exe /FI "WINDOWTITLE eq src.main" >nul 2>&1
    pause
    exit /b 1
)

REM 启动前端
echo [启动] 启动前端界面...
echo.
echo ======================================
echo    服务已启动！
echo ======================================
echo [√] 后端服务: http://localhost:8000
echo [√] 前端界面: http://localhost:8501
echo [√] API文档:  http://localhost:8000/docs
echo ======================================
echo.
echo 关闭此窗口将停止所有服务
echo.

REM 启动前端
streamlit run app.py

REM 前端退出后，停止后端
echo.
echo [停止] 正在停止后端服务...
taskkill /F /IM python.exe /FI "WINDOWTITLE eq src.main" >nul 2>&1
echo [√] 后端服务已停止
goto end

:stop_all
echo [停止] 正在停止所有服务...

REM 停止FastAPI
tasklist | find /I "python.exe" | find /I "src.main" >nul 2>&1
if %errorlevel% equ 0 (
    taskkill /F /IM python.exe /FI "WINDOWTITLE eq src.main" >nul 2>&1
    echo [√] 后端服务已停止
) else (
    echo [   ] 后端服务未运行
)

REM 停止Streamlit
tasklist | find /I "streamlit.exe" >nul 2>&1
if %errorlevel% equ 0 (
    taskkill /F /IM streamlit.exe >nul 2>&1
    echo [√] 前端服务已停止
) else (
    echo [   ] 前端服务未运行
)

echo.
echo [√] 所有服务已停止
goto end

:invalid_choice
echo [错误] 无效的选项
pause
exit /b 1

:end
pause
