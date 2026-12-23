@echo off
echo Building Mach3 Python Bridge DLL...
pushd "%~dp0"

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto novs

REM Prefer VS2022 (ships the v143 toolset the project uses), then whatever is newest.
set "MSBUILD="
for /f "usebackq delims=" %%i in (`call "%VSWHERE%" -version "[17.0,18.0)" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -find MSBuild\**\Bin\MSBuild.exe`) do set "MSBUILD=%%i"
if not defined MSBUILD for /f "usebackq delims=" %%i in (`call "%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -find MSBuild\**\Bin\MSBuild.exe`) do set "MSBUILD=%%i"
if not defined MSBUILD goto novs

"%MSBUILD%" mach3_python_bridge.vcxproj /p:Configuration=Release /p:Platform=Win32 /verbosity:minimal
if errorlevel 1 goto failed

echo.
echo Build successful: Release\mach3_python_bridge.dll
echo Copy this file to your Mach3 PlugIns directory.
pause
popd
exit /b 0

:novs
echo Error: no Visual Studio or Build Tools with the C++ tools found.
pause
popd
exit /b 1

:failed
echo.
echo Build failed. Check the error messages above.
pause
popd
exit /b 1
