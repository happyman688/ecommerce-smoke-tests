@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem run.bat          - все проверки сайта
rem run.bat smoke    - только критичные пути (можно ли купить)
rem run.bat browsers - смоук в Chrome, Safari, Opera, Яндекс Браузере
rem run.bat zeros    - проверки + поиск товаров с нулевой ценой
rem run.bat order    - проверки + реальный заказ (попадёт в CRM!)
rem run.bat brands   - только бренды по-русски (около минуты)
rem run.bat sections - только товары Jacob Delafon без раздела (несколько минут)
if /i "%1"=="smoke" (python run.py --smoke --fast) else if /i "%1"=="browsers" (python run.py --smoke --fast --browsers=all) else if /i "%1"=="brands" (python run.py --skip-tests --brands) else if /i "%1"=="sections" (python run.py --skip-tests --no-section=jacob_delafon) else if /i "%1"=="zeros" (python run.py --zeros) else if /i "%1"=="order" (python run.py --place-order) else (python run.py)
pause
