@echo off
setlocal
pushd "%~dp0"
if not exist build mkdir build
set "opt=/nologo /std:c++17 /EHsc /MT /O2 /fp:precise /D_CRT_SECURE_NO_WARNINGS /Oi /Ot /arch:AVX2 /GL /Gw /Gy /Ob3 /DFAST_TIER /LD"
if /i "%~1"=="team" goto team
cl.exe %opt% src\Flow.cpp src\Surfaces.cpp /Fo:build\ /Fe:src\Accelerated.dll /link /IMPLIB:build\Accelerated.lib
if errorlevel 1 exit /b 1
if /i "%~1"=="solver" exit /b 0
:team
cl.exe %opt% src\Crowd.cpp /Fo:build\Crowd.obj /Fe:src\Priority.dll /link /IMPLIB:build\Priority.lib
if errorlevel 1 exit /b 1
popd
exit /b 0
