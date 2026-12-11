@echo off
cd /d C:\evo
:loop
"C:\evo\py\python.exe" C:\evo\evo_loop.py --rounds 1000 --sleep-on-error 300 >> C:\evo\run.out 2>&1
timeout /t 60 /nobreak >nul
goto loop