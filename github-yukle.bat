@echo off
cd /d %~dp0
where git >nul 2>nul || winget install -e --id Git.Git
where gh >nul 2>nul || winget install -e --id GitHub.cli
where git >nul 2>nul && where gh >nul 2>nul || (echo Kurulum bitti. Bu pencereyi kapatip dosyayi tekrar calistir. & pause & exit /b)
gh auth status >nul 2>nul || gh auth login --web --git-protocol https -s workflow
gh auth setup-git
if not exist .git git init -b main
git config user.name >nul || git config user.name Pnr
git config user.email >nul || git config user.email pnr@users.noreply.github.com
git add -A
git commit -m "Pnr Deck"
git remote get-url origin >nul 2>nul && git push -u origin main || gh repo create pnrdeck --private --source . --push
echo Derleme basliyor, 5-10 dakika surebilir...
timeout /t 20 >nul
for /f %%i in ('gh run list --limit 1 --json databaseId -q ".[0].databaseId"') do set NO=%%i
gh run watch %NO% --exit-status || (gh run view %NO% --log-failed > hata.txt & echo Hata oldu, hata.txt dosyasini gonder. & pause & exit /b)
gh run download %NO% -D indirilenler
echo Hazir: indirilenler klasoru
pause
