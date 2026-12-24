@echo off
rem Delete label print jobs that are more than a week old.
setlocal

set "SPOOL=%~1"
if "%SPOOL%"=="" set "SPOOL=C:\Spool\Labels"

forfiles /p "%SPOOL%" /s /m *.prn /d -8 /c "cmd /c if @isdir==FALSE del /q @path"
