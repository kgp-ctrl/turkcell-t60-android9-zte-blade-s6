@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Turkcell T60 (P839T60) - EDL Flasher

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "QDL=%ROOT%\tools\qdl\qdl.exe"
if not exist "%QDL%" if exist "%ROOT%\qdl.exe" set "QDL=%ROOT%\qdl.exe"
if not exist "%QDL%" for %%I in (qdl.exe) do if not "%%~$PATH:I"=="" set "QDL=%%~$PATH:I"

set "ADB=%ROOT%\tools\adb\adb.exe"
if not exist "%ADB%" if exist "%ROOT%\platform-tools\adb.exe" set "ADB=%ROOT%\platform-tools\adb.exe"
if not exist "%ADB%" for %%I in (adb.exe) do if not "%%~$PATH:I"=="" set "ADB=%%~$PATH:I"

set "LOADER=%ROOT%\images\0090b0e100040000_9764995d53559360_fhprg_peek.bin"
set "BOOT_IMG=%ROOT%\images\boot_t60_android9.img"
set "REC_IMG=%ROOT%\images\recovery_t60_android9.img"
set "SYS_IMG=%ROOT%\images\system_t60_android9_gapps.img"
set "BACKUP_DIR=%ROOT%\stock_backup"

:MENU
cls
echo ============================================================================
echo   Turkcell T60 (ZTE P839T60) - Android 9 EDL Flasher
echo ============================================================================
echo.
echo   [1] Backup + Verify + Flash  (Recommended)
echo   [2] Backup stock partitions only
echo   [3] Flash only (skip backup)
echo   [4] Verify device via ADB
echo   [5] Restore stock boot ^& recovery
echo   [0] Exit
echo.
set /p "CHOICE=Select an option [0-5]: "

if "%CHOICE%"=="1" goto FULL_INSTALL
if "%CHOICE%"=="2" goto BACKUP_ONLY
if "%CHOICE%"=="3" goto FLASH_ONLY
if "%CHOICE%"=="4" goto VERIFY_ADB
if "%CHOICE%"=="5" goto RESTORE_STOCK
if "%CHOICE%"=="0" exit /b 0
goto MENU

:CHECK_QDL
if not exist "%QDL%" (
    echo.
    echo [ERROR] qdl.exe not found.
    echo Place qdl.exe in "%ROOT%\tools\qdl\qdl.exe" from the Releases package.
    pause
    exit /b 1
)
if not exist "%LOADER%" (
    echo.
    echo [ERROR] Firehose loader not found: "%LOADER%"
    pause
    exit /b 1
)
exit /b 0

:CHECK_IMAGES
set "MISSING=0"
for %%F in ("%BOOT_IMG%" "%REC_IMG%" "%SYS_IMG%") do (
    if not exist %%F (
        echo [MISSING] %%~F
        set "MISSING=1"
    )
)
if "%MISSING%"=="1" (
    echo.
    echo [ERROR] Release images are missing in "%ROOT%\images\".
    echo Extract the Releases package into this folder first.
    pause
    exit /b 1
)
exit /b 0

:VERIFY_CHECKSUMS
echo.
echo [STEP] Checking SHA-256 hashes...
if not exist "%ROOT%\SHA256SUMS.txt" (
    echo [ERROR] SHA256SUMS.txt not found. Cannot verify image integrity.
    pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root = $env:ROOT; $ok = $true; $expected = 0; $checked = 0; " ^
  "Get-Content (Join-Path $root 'SHA256SUMS.txt') | ForEach-Object { " ^
  "  if ($_ -match '^([0-9a-fA-F]{64})\s+(.+)$') { " ^
  "    $expected++; $exp = $matches[1].ToLower(); $rel = $matches[2].Trim() -replace '/', '\'; " ^
  "    $full = Join-Path $root $rel; " ^
  "    if (Test-Path $full) { " ^
  "      $checked++; $got = (Get-FileHash -Algorithm SHA256 $full).Hash.ToLower(); " ^
  "      if ($got -eq $exp) { Write-Host '  [OK]  ' $rel -ForegroundColor Green } " ^
  "      else { Write-Host '  [FAIL]' $rel '(mismatch)' -ForegroundColor Red; $ok = $false } " ^
  "    } else { Write-Host '  [MISS]' $rel -ForegroundColor Red; $ok = $false } " ^
  "  } " ^
  "}; if ((-not $ok) -or ($expected -eq 0) -or ($checked -lt $expected)) { exit 1 }"
if errorlevel 1 (
    echo.
    echo [ABORTED] Checksum verification failed. Re-download the image before flashing.
    pause
    exit /b 1
)
exit /b 0

:WAIT_EDL
echo.
echo ----------------------------------------------------------------------------
echo  Waiting for EDL (9008) device...
echo ----------------------------------------------------------------------------
echo  1. Power off the phone and unplug USB.
echo  2. Hold Volume Up + Volume Down.
echo  3. Plug USB into PC while holding both buttons (~3 seconds; screen stays black).
echo.
if exist "%ADB%" (
    echo  If USB debugging is enabled on a running system, press [A] for adb reboot edl.
    set /p "EDL_OPT=Press A + Enter for ADB reboot edl, or Enter to wait: "
    if /i "!EDL_OPT!"=="A" (
        "%ADB%" start-server >nul 2>&1
        "%ADB%" reboot edl
    )
)
set "WARNED_DRV=0"
:EDL_LOOP
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match 'VID_05C6&PID_9008' -or $_.FriendlyName -match 'QHSUSB|9008' }; " ^
  "if (-not $d) { exit 1 }; " ^
  "$ok = $d | Where-Object { $_.Status -eq 'OK' }; " ^
  "if ($ok) { Write-Host ('  [FOUND] ' + $ok[0].FriendlyName + ' (' + $ok[0].InstanceId + ')') -ForegroundColor Green; exit 0 }; " ^
  "exit 2"
set "EDL_RC=%errorlevel%"
if "%EDL_RC%"=="0" (
    timeout /t 2 /nobreak >nul
    exit /b 0
)
if "%EDL_RC%"=="2" if "%WARNED_DRV%"=="0" (
    echo   [WARN] EDL device detected, but WinUSB driver is missing or not ready.
    echo          Open Zadig -^> Options -^> List All Devices -^> install WinUSB for QHSUSB__BULK (05C6:9008).
    set "WARNED_DRV=1"
)
timeout /t 2 /nobreak >nul
goto EDL_LOOP

:DO_BACKUP
set "DID_BACKUP=0"
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"
if exist "%BACKUP_DIR%\modemst1.img" (
    echo.
    echo [INFO] Backup already exists in "%BACKUP_DIR%".
    set /p "OVW=Overwrite existing stock_backup? (y/N): "
    if /i not "!OVW!"=="Y" (
        echo Keeping existing backup.
        exit /b 0
    )
)
echo.
echo [STEP] Backing up EFS, bootloader, and stock boot/recovery (~15s)...
"%QDL%" -s emmc "%LOADER%" ^
  read modemst1 "%BACKUP_DIR%\modemst1.img" ^
  read modemst2 "%BACKUP_DIR%\modemst2.img" ^
  read fsg "%BACKUP_DIR%\fsg.img" ^
  read fsc "%BACKUP_DIR%\fsc.img" ^
  read persist "%BACKUP_DIR%\persist.img" ^
  read devinfo "%BACKUP_DIR%\devinfo.img" ^
  read ztecfg "%BACKUP_DIR%\ztecfg.img" ^
  read boot "%BACKUP_DIR%\boot.img" ^
  read recovery "%BACKUP_DIR%\recovery.img" ^
  read misc "%BACKUP_DIR%\misc.img" ^
  read aboot "%BACKUP_DIR%\aboot.img" ^
  read tz "%BACKUP_DIR%\tz.img" ^
  read rpm "%BACKUP_DIR%\rpm.img" ^
  read sbl1 "%BACKUP_DIR%\sbl1.img" ^
  read hyp "%BACKUP_DIR%\hyp.img"
if errorlevel 1 (
    echo.
    echo [ERROR] Backup failed. Check USB cable and WinUSB driver (see INSTALL.md).
    pause
    exit /b 1
)
set "DID_BACKUP=1"
echo.
echo [OK] Backup saved to "%BACKUP_DIR%". Keep this folder safe.
exit /b 0

:DO_FLASH
echo.
echo [STEP] Flashing boot, recovery, and system (~95s)... Do not unplug USB.
if exist "%BACKUP_DIR%\misc.img" (
    "%QDL%" -s emmc "%LOADER%" write boot "%BOOT_IMG%" write recovery "%REC_IMG%" write system "%SYS_IMG%" write misc "%BACKUP_DIR%\misc.img"
) else (
    "%QDL%" -s emmc "%LOADER%" write boot "%BOOT_IMG%" write recovery "%REC_IMG%" write system "%SYS_IMG%"
)
if errorlevel 1 (
    echo.
    echo [ERROR] Flash failed. Re-enter EDL mode and try again.
    pause
    exit /b 1
)
echo.
echo [OK] Flash complete. Phone is rebooting.
echo      If upgrading from Android 5.0.2, boot recovery (Vol+ + Power) and factory reset.
pause
exit /b 0

:FULL_INSTALL
call :CHECK_QDL || goto MENU
call :CHECK_IMAGES || goto MENU
call :VERIFY_CHECKSUMS || goto MENU
call :WAIT_EDL
call :DO_BACKUP || goto MENU
if "%DID_BACKUP%"=="1" (
    echo.
    echo Note: qdl resets the phone after backup.
    echo Unplug USB, re-enter EDL mode ^(Vol+ + Vol- + USB^), then press any key to flash.
    pause
    call :WAIT_EDL
)
call :DO_FLASH
goto MENU

:BACKUP_ONLY
call :CHECK_QDL || goto MENU
call :WAIT_EDL
call :DO_BACKUP
pause
goto MENU

:FLASH_ONLY
call :CHECK_QDL || goto MENU
call :CHECK_IMAGES || goto MENU
call :VERIFY_CHECKSUMS || goto MENU
echo.
echo [WARNING] Only continue if you already backed up modemst1, modemst2, fsg, and persist.
set /p "CONF=Type YES to flash without backup: "
if /i not "%CONF%"=="YES" goto MENU
call :WAIT_EDL
call :DO_FLASH
goto MENU

:VERIFY_ADB
cls
echo ============================================================================
echo   Device Check via ADB
echo ============================================================================
if not exist "%ADB%" (
    echo [ERROR] adb.exe not found in tools\adb\ or PATH.
    pause
    goto MENU
)
"%ADB%" start-server >nul 2>&1
"%ADB%" wait-for-device
echo.
echo --- Device & Kernel ---
"%ADB%" shell "getprop ro.product.model; uname -a"
echo.
echo --- Cameras ---
"%ADB%" shell "dumpsys media.camera | grep -E 'Number of camera|Has a flash|Facing:|Orientation:'"
echo.
echo --- Sensors ---
"%ADB%" shell "dumpsys sensorservice | grep -E 'Total [0-9]+ h/w sensors|Turkcell T60'"
echo.
echo --- Memory ---
"%ADB%" shell "free -m"
echo.
echo --- Crash log ---
"%ADB%" shell "logcat -b crash -d | tail -n 15"
echo.
pause
goto MENU

:RESTORE_STOCK
call :CHECK_QDL || goto MENU
if not exist "%BACKUP_DIR%\boot.img" (
    echo [ERROR] "%BACKUP_DIR%\boot.img" not found.
    pause
    goto MENU
)
echo.
set /p "RCONF=Type YES to restore stock boot, recovery, and misc: "
if /i not "%RCONF%"=="YES" goto MENU
call :WAIT_EDL
"%QDL%" -s emmc "%LOADER%" write boot "%BACKUP_DIR%\boot.img" write recovery "%BACKUP_DIR%\recovery.img" write misc "%BACKUP_DIR%\misc.img"
echo.
echo Done. If returning to Android 5.0.2, also flash your stock system.img.
pause
goto MENU
