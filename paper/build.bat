@echo off
setlocal EnableExtensions
pushd "%~dp0" || exit /b 1
where xelatex >nul 2>&1 || goto :missing
where bibtex >nul 2>&1 || goto :missing
if not exist build mkdir build
if not "%~2"=="" goto :usage
if "%~1"=="" goto :both
if /I "%~1"=="all" goto :both
if /I "%~1"=="en" goto :en
if /I "%~1"=="zh" goto :zh
:usage
echo Usage: build.bat [all^|en^|zh]
goto :failure
:both
call :paper GingerGrid-en || goto :failure
:zh
call :paper GingerGrid-zh || goto :failure
goto :success
:en
call :paper GingerGrid-en || goto :failure
goto :success
:paper
set "opts=-no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error -output-directory=build"
xelatex %opts% "%~1.tex" || exit /b 1
bibtex "build/%~1" || exit /b 1
xelatex %opts% "%~1.tex" || exit /b 1
xelatex %opts% "%~1.tex" || exit /b 1
findstr /L /C:"undefined references" /C:"undefined citations" /C:"Missing character:" /C:"Overfull \hbox" /C:"Overfull \vbox" "build\%~1.log" >nul && exit /b 1
echo Built build\%~1.pdf
exit /b 0
:missing
echo Install XeLaTeX and BibTeX. See README.md.
:failure
echo Build failed. See build logs.
popd
exit /b 1
:success
popd
exit /b 0
