@echo off
cd /d %~dp0
if not exist .venv py -m venv .venv
.venv\Scripts\pip install -q -r requirements.txt pyinstaller
.venv\Scripts\pyinstaller --noconfirm --onefile --noconsole --name PnrDeck --add-data "panel.html;." --collect-submodules pynput uygulama.py
echo Uygulama dist klasorunde
pause
