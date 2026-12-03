@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Cai dat Oil Agent

set "OIL_INSTALLER_ROOT=%~dp0"
set "OIL_INSTALLER_PS1=%OIL_INSTALLER_ROOT%installer\windows\Install-OilAgent.ps1"

if not exist "%OIL_INSTALLER_PS1%" (
  echo [LOI] Khong tim thay script cai dat:
  echo       %OIL_INSTALLER_PS1%
  echo Hay giai nen day du goi Oil Agent truoc khi chay.
  pause
  exit /b 2
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%OIL_INSTALLER_PS1%" %*
set "OIL_INSTALLER_EXIT=%ERRORLEVEL%"

if "%OIL_INSTALLER_EXIT%"=="0" (
  echo.
  if /i "%~1"=="-DryRun" (
    echo Dry-run hoan tat. Chua cai dat hay khoi dong dich vu nao.
  ) else (
    echo Oil Agent da san sang.
  )
) else if "%OIL_INSTALLER_EXIT%"=="3010" (
  echo.
  echo Windows can khoi dong lai. Bo cai se tu tiep tuc sau khi dang nhap lai.
) else (
  echo.
  echo Cai dat chua hoan tat. Ma loi: %OIL_INSTALLER_EXIT%
  echo Xem log trong thu muc installer\windows\logs.
)

pause
exit /b %OIL_INSTALLER_EXIT%
