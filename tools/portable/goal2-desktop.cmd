@echo off
rem [designed: owner, 2026-11-03, T169; T169 on 2026-12-13] The superseded desktop window's launcher, beside goal2.cmd
rem (which starts the new window): goal2_launch.py with --window desktop under the bundled CPython's pythonw.exe, so the
rem same environment as goal2.cmd's (the bundled PyPy for the engine), then goal2.desktop with every argument
rem (docs/packaging.md). A development build only.
"%~dp0python\pythonw.exe" "%~dp0goal2_launch.py" --window desktop %*
exit /b %ERRORLEVEL%
