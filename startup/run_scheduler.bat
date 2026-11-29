@echo off
cd /d "C:\Users\Administrator\Desktop\webscrap"

"C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe" -u manage.py run_scheduler >> "startup\scheduler.log" 2>&1