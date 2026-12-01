@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Generando icono...
python -c "import main; main.make_icon('fotosimple.ico')"
echo.
echo Compilando ejecutable unico...
python -m PyInstaller --noconfirm --onefile --windowed --clean ^
  --name "FotoSimple" ^
  --icon "fotosimple.ico" ^
  --add-data "fotosimple.ico;." ^
  --hidden-import=PIL._tkinter_finder ^
  --exclude-module numpy --exclude-module matplotlib --exclude-module PyQt5 --exclude-module PySide6 ^
  main.py
echo.
if exist "dist\FotoSimple.exe" (
  echo LISTO: dist\FotoSimple.exe
) else (
  echo ERROR: no se genero el ejecutable.
)
pause
