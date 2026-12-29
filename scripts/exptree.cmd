@echo off
rem Run the exp-design CLI from anywhere:  scripts\exptree.cmd prioritize projects\euv-resist\tree.yaml
setlocal
set PYTHONPATH=%~dp0..\src;%PYTHONPATH%
python -m exptree.cli %*
