@echo off
chcp 65001 >nul
cd /d "C:\Users\25714\Desktop\项目\wanweigang-kb"
set PYTHONIOENCODING=utf8
uvicorn app.main:app --host 127.0.0.1 --port 8011
