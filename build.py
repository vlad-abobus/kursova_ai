import os
import subprocess
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    dist_dir = os.path.join(here, "dist")

    print("=" * 60)
    print("  Сборка Генератора курсовой работы (PyInstaller)")
    print("=" * 60)

    venv_python = sys.executable

    print("[1/3] Установка PyInstaller...")
    subprocess.check_call([venv_python, "-m", "pip", "install", "pyinstaller"])

    print("[2/3] Запуск PyInstaller...")
    subprocess.check_call([
        venv_python, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name", "CourseworkGenerator",
        "--icon", "NONE",
        "--add-data", "apikey.txt;.",
        "--add-data", "config.py;.",
        "--add-data", "core;core",
        "--add-data", "utils;utils",
        "--hidden-import", "openai",
        "--hidden-import", "customtkinter",
        "--hidden-import", "docx",
        "--hidden-import", "PIL",
        "--hidden-import", "queue",
        "--collect-submodules", "openai",
        "--collect-submodules", "customtkinter",
        "main.py"
    ], cwd=here)

    print("[3/3] Копирование вспомогательных файлов...")
    import shutil
    for f in ("apikey.txt",):
        src = os.path.join(here, f)
        dst = os.path.join(dist_dir, f)
        if os.path.exists(src):
            shutil.copy2(src, dst)

    print("=" * 60)
    print(f"  Готово! Исполняемый файл:")
    print(f"    {os.path.join(dist_dir, 'CourseworkGenerator.exe')}")
    print("=" * 60)


if __name__ == "__main__":
    main()
