@echo off
rem Сборка exe: нужен Python с tkinter (стандартная установка)
pip install pyinstaller
pyinstaller --onefile --noconsole --name Lab4 main.py
echo Готово: dist\Lab4.exe
