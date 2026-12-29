@echo off
cd /d "%~dp0"
if not exist petpack mkdir petpack
if not exist static\amiya mkdir static\amiya
if exist *.zip (for %%z in (*.zip) do tar -xf "%%z" -C petpack) else (
  curl.exe -L --fail -o petpack\amiya.zip https://codexpet.xyz/api/pets/amiya-3/download || (echo FAILED& pause& exit /b 1)
  tar -xf petpack\amiya.zip -C petpack
)
for /r petpack %%f in (spritesheet.*) do copy /y "%%f" static\amiya\spritesheet.webp
if not exist static\amiya\spritesheet.webp (echo NO SPRITESHEET FOUND& pause& exit /b 1)
echo DONE
pause
