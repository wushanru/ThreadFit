@echo off
setlocal
cd /d "%~dp0"
if not defined VCToolsInstallDir call "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cl.exe /nologo /std:c++17 /EHsc /MT /O2 /fp:precise /arch:AVX2 /LD Fast.cpp /Fe:Fast.dll /link opengl32.lib
