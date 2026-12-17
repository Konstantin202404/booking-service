@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Запуск сервиса записи: http://127.0.0.1:8780  (админка /admin)
echo Остановка: Ctrl+C в этом окне.
python server.py
pause
