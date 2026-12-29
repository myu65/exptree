@echo off
rem Rebuild the literature pipeline end to end.
setlocal
cd /d "%~dp0.."
python scripts\collect_literature.py || exit /b 1
python scripts\curate_literature.py || exit /b 1
python scripts\fetch_pdfs.py || exit /b 1
python scripts\build_litdb.py || exit /b 1
echo done.
