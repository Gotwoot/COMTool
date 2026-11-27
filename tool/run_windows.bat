@echo off
rem COMTool Windows 一键运行脚本（从源码运行，不生成 exe）
rem 双击本文件，或在 cmd 中执行：tool\run_windows.bat
setlocal
cd /d "%~dp0.."

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 创建虚拟环境 .venv
    %PY% -m venv .venv || goto :err
)
echo [2/3] 安装依赖 requirements.txt
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :err

echo [3/3] 启动 COMTool
".venv\Scripts\python.exe" "COMTool\Main.py"
goto :eof

:err
echo.
echo [ERROR] 执行失败：请确认已安装 Python 3.8+（建议 3.9 x64）并加入 PATH，且网络可访问 pypi。
pause
