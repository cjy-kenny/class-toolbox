@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   班级工具箱 - 一键打包脚本
echo ============================================

echo.
echo [1/4] 安装依赖（需要已安装 Python 3.10+）...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo 依赖安装失败，请检查：
    echo   1. 是否已安装 Python 并加入 PATH（命令行输入 python --version 验证）
    echo   2. 网络是否可用；离线环境请参考 README「离线安装依赖」章节
    pause
    exit /b 1
)

echo.
echo [2/4] 生成应用图标 app.ico ...
python make_icon.py
if errorlevel 1 (
    echo.
    echo 图标生成失败，将不使用自定义图标继续打包。
)

echo.
echo [3/4] 使用 PyInstaller 打包（onefile + windowed + 图标）...
if exist app.ico (
    python -m PyInstaller --noconfirm --clean --onefile --windowed --icon "app.ico" --name "班级工具箱" main.py
) else (
    python -m PyInstaller --noconfirm --clean --onefile --windowed --name "班级工具箱" main.py
)
if errorlevel 1 (
    echo.
    echo 打包失败，请查看上方错误信息。
    pause
    exit /b 1
)

echo.
echo [4/4] 完成！
echo 打包后的程序在 dist 目录：dist\班级工具箱.exe
echo 双击即可运行，无需管理员权限。
echo.
pause
