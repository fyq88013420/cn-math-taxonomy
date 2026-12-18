@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
set "LOG=%TEMP%\cn-math-taxonomy-run.log"
set "NOPAUSE="
if /i "%~1"=="--no-pause" set "NOPAUSE=1"

title cn-math-taxonomy 一键校验
echo ============================================================
echo   cn-math-taxonomy 数据校验（npm test）
echo   目录：%CD%
echo   开始：%DATE% %TIME%
echo ============================================================
echo.
echo 正在运行完整校验（validate / verify_questions / check_doc_numbers /
echo check_figures 及全部 tests），可能需要 1-3 分钟，请稍候...
echo.

call npm test > "%LOG%" 2>&1
set "RC=%ERRORLEVEL%"

type "%LOG%"
echo.
echo ------------------------------------------------------------
if "%RC%"=="0" (
  echo [通过] 全部校验通过（退出码 0）
) else (
  echo [失败] 校验未通过（退出码 %RC%）
  echo 完整日志：%LOG%
)
echo ------------------------------------------------------------
echo.
if not defined NOPAUSE (
  echo 按任意键关闭窗口...
  pause >nul
)
exit /b %RC%
