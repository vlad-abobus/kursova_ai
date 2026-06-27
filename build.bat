@echo off
chcp 65001 >nul
title Сборка Генератора курсовой работы
echo ============================================================
echo   Сборка Генератора курсовой работы (PyInstaller)
echo ============================================================
echo.

echo [1/3] Установка PyInstaller...
call pip install pyinstaller
if %errorlevel% neq 0 (
    echo Ошибка: не удалось установить PyInstaller
    pause
    exit /b 1
)

echo [2/3] Запуск PyInstaller...
call python -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "CourseworkGenerator" ^
    --add-data "apikey.txt;." ^
    --add-data "config.py;." ^
    --add-data "core;core" ^
    --add-data "utils;utils" ^
    --hidden-import openai ^
    --hidden-import customtkinter ^
    --hidden-import docx ^
    --hidden-import PIL ^
    --hidden-import queue ^
    --collect-submodules openai ^
    --collect-submodules customtkinter ^
    main.py

if %errorlevel% neq 0 (
    echo Ошибка: сборка не удалась
    pause
    exit /b 1
)

echo [3/3] Копирование вспомогательных файлов...
copy /Y apikey.txt dist\ >nul 2>&1

echo ============================================================
echo   Готово! Исполняемый файл:
echo     dist\CourseworkGenerator.exe
echo ============================================================
pause
