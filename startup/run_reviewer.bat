@echo off
cd /d "C:\Users\Administrator\Desktop\webscrap"

"C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe" -u manage.py run_reviewer >> "startup\reviewer.log" 2>&1