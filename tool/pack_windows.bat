@echo off
rem COMTool Windows 打包脚本（PyInstaller，必须在 Windows 上执行）
rem 产物：dist\comtool\comtool.exe 以及根目录 comtool_windows_v3.4.1.zip
rem 说明：官方 pack.py 依赖 7-Zip（7z）生成 .7z；本脚本改用 PowerShell 压缩，无需额外安装。
setlocal
cd /d "%~dp0.."

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv || goto :err
)
echo [1/4] 安装运行依赖
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :err

echo [2/4] 安装 PyInstaller
".venv\Scripts\python.exe" -m pip install pyinstaller pyinstaller-hooks-contrib || goto :err

echo [3/4] 更新翻译（可选，缺 Babel 时会失败不影响打包）
".venv\Scripts\python.exe" "COMTool\i18n.py" finish

echo [4/4] PyInstaller 打包
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean ^
    -p "COMTool" ^
    --add-data "COMTool/assets;assets" ^
    --add-data "COMTool/locales;locales" ^
    --add-data "COMTool/protocols;protocols" ^
    --add-data "README.MD;." ^
    --add-data "README_ZH.MD;." ^
    -i "COMTool/assets/logo.ico" ^
    -w "COMTool/Main.py" -n comtool || goto :err

powershell -NoProfile -Command "if (Test-Path 'comtool_windows_v3.4.1.zip') { Remove-Item 'comtool_windows_v3.4.1.zip' }; Compress-Archive -Path 'dist\comtool\*' -DestinationPath 'comtool_windows_v3.4.1.zip' -Force"

echo.
echo [OK] 绿色版目录：dist\comtool （入口 comtool.exe）
echo [OK] 压缩包：comtool_windows_v3.4.1.zip
pause
goto :eof

:err
echo.
echo [ERROR] 打包失败，请查看上方日志。
pause
