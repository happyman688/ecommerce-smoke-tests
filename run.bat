@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem run.bat          - проверки сайта
rem run.bat zeros    - проверки + поиск товаров с нулевой ценой
rem run.bat order    - проверки + реальный заказ (попадёт в CRM!)
if /i "%1"=="zeros" (python run.py --zeros) else if /i "%1"=="order" (python run.py --place-order) else (python run.py)
pause
