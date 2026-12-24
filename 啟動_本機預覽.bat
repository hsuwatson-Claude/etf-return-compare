@echo off
chcp 65001 >nul
title ETF 報酬比較（本機預覽 8507）
cd /d "%~dp0"
echo 網址：http://localhost:8507
echo 要關閉：按 Ctrl + C，或直接關視窗
python -m streamlit run app.py --server.port 8507
pause >nul
