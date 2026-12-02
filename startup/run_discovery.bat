@echo off
cd /d "C:\Users\Administrator\Desktop\webscrap"

"C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe" -u manage.py run_discovery --limit 10 >> "startup\discovery.log" 2>&1
