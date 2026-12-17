Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "WinVer.nsh"
!include "Sections.nsh"

!ifndef PAYLOAD
  !error "PAYLOAD is required"
!endif
!ifndef SOURCE_EXE
  !error "SOURCE_EXE is required"
!endif
!ifndef OUTPUT
  !error "OUTPUT is required"
!endif
!ifndef APP_VERSION
  !error "APP_VERSION is required"
!endif

Var LegacyDir
Name "Teleportation Cam"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\TeleportationCam"
InstallDirRegKey HKCU "Software\TeleportationCam\Installer" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 16
BrandingText "Teleportation Cam • Hiệu ứng webcam trên máy"
Icon "${PAYLOAD}\_internal\assets\teleportationcam.ico"
UninstallIcon "${PAYLOAD}\_internal\assets\teleportationcam.ico"
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=1066 "ProductName" "Teleportation Cam"
VIAddVersionKey /LANG=1066 "FileDescription" "Bộ cài Teleportation Cam"
VIAddVersionKey /LANG=1066 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=1066 "LegalCopyright" "Teleportation Cam"

!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Cài đặt Teleportation Cam"
!define MUI_WELCOMEPAGE_TEXT "Vui lòng đóng Teleportation Cam trước khi cài đặt.$\r$\n$\r$\nỨng dụng chỉ bật camera khi bạn yêu cầu."
!define MUI_FINISHPAGE_RUN "$INSTDIR\TeleportationCam.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Mở Teleportation Cam"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE ValidateInstallDirectory
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Vietnamese"

Function ValidateInstallDirectory
  ${GetFileName} "$INSTDIR" $0
  ${If} $0 != "TeleportationCam"
    MessageBox MB_OK|MB_ICONSTOP "Thư mục cài đặt phải có tên cuối là TeleportationCam, ví dụ C:\Users\ban\AppData\Local\Programs\TeleportationCam." /SD IDOK
    SetErrorLevel 2
    Abort
  ${EndIf}
FunctionEnd

Section "Ứng dụng và biểu tượng Start Menu" SEC_APP
  SectionIn RO
  Call ValidateInstallDirectory
  ${If} $LegacyDir != ""
    StrLen $1 "$LegacyDir\"
    StrCpy $0 "$INSTDIR\" $1
    ${If} $0 == "$LegacyDir\"
      MessageBox MB_OK|MB_ICONSTOP "Hãy chọn thư mục bên ngoài bản cài cũ." /SD IDOK
      SetErrorLevel 2
      Quit
    ${EndIf}
    ClearErrors
    FileOpen $0 "$LegacyDir\AnimeCamFX.exe" a
    IfErrors app_busy
    FileClose $0
  ${EndIf}
  ; Refuse to upgrade a running app before modifying its installed files.
  IfFileExists "$INSTDIR\TeleportationCam.exe" 0 app_not_running
  ClearErrors
  FileOpen $0 "$INSTDIR\TeleportationCam.exe" a
  IfErrors app_busy
  FileClose $0
  Goto app_not_running
  app_busy:
    MessageBox MB_OK|MB_ICONSTOP "Hãy thoát Teleportation Cam trước khi cập nhật." /SD IDOK
    SetErrorLevel 2
    Quit
  app_not_running:
  ; Replace the owned runtime to avoid stale dependencies from older releases.
  IfFileExists "$INSTDIR\teleportationcam-install.id" 0 copy_payload
  FileOpen $0 "$INSTDIR\teleportationcam-install.id" r
  FileRead $0 $1
  FileClose $0
  StrCmp $1 "TeleportationCam-owned-install-v1$\r$\n" 0 copy_payload
  RMDir /r "$INSTDIR\_internal"
  copy_payload:
  ClearErrors
  SetOutPath "$INSTDIR"
  File /oname=TeleportationCam.exe "${PAYLOAD}\${SOURCE_EXE}"
  SetOutPath "$INSTDIR\_internal"
  File /r "${PAYLOAD}\_internal\*.*"
  SetOutPath "$INSTDIR"
  FileOpen $0 "$INSTDIR\teleportationcam-install.id" w
  FileWrite $0 "TeleportationCam-owned-install-v1$\r$\n"
  FileClose $0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\TeleportationCam\Installer" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "DisplayName" "Teleportation Cam"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "Publisher" "Teleportation Cam"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "DisplayIcon" "$INSTDIR\TeleportationCam.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "QuietUninstallString" '$\"$INSTDIR\Uninstall.exe$\" /S'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam" "NoRepair" 1
  ${If} ${Errors}
    MessageBox MB_OK|MB_ICONSTOP "Không thể hoàn tất cài đặt Teleportation Cam. Hãy chạy lại bộ cài." /SD IDOK
    SetErrorLevel 2
    Quit
  ${EndIf}
  ; Only retire the registered, verified old installation after installing the new one.
  ${If} $LegacyDir != ""
    Delete "$LegacyDir\AnimeCamFX.exe"
    Delete "$LegacyDir\Uninstall.exe"
    RMDir /r "$LegacyDir\_internal"
    Delete "$LegacyDir\animecam-install.id"
    RMDir "$LegacyDir"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AnimeCamFX"
    DeleteRegKey HKCU "Software\AnimeCamFX\Installer"
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AnimeCamFX"
    Delete "$DESKTOP\AnimeCam FX.lnk"
    Delete "$DESKTOP\AnimeCam FX - Google Meet.lnk"
    Delete "$DESKTOP\AnimeCam FX - Zoom.lnk"
    Delete "$SMPROGRAMS\AnimeCam FX\AnimeCam FX.lnk"
    Delete "$SMPROGRAMS\AnimeCam FX\Google Meet cùng AnimeCam.lnk"
    Delete "$SMPROGRAMS\AnimeCam FX\Zoom cùng AnimeCam.lnk"
    Delete "$SMPROGRAMS\AnimeCam FX\Gỡ cài đặt.lnk"
    RMDir "$SMPROGRAMS\AnimeCam FX"
  ${EndIf}
  CreateDirectory "$SMPROGRAMS\Teleportation Cam"
  CreateShortCut "$SMPROGRAMS\Teleportation Cam\Teleportation Cam.lnk" "$INSTDIR\TeleportationCam.exe" "" "$INSTDIR\TeleportationCam.exe"
  CreateShortCut "$SMPROGRAMS\Teleportation Cam\Gỡ cài đặt.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Camera ảo Teleportation Cam (Windows 11)" SEC_VCAM
  ${IfNot} ${AtLeastBuild} 22000
    Goto source_done
  ${EndIf}
  InitPluginsDir
  File /oname=$PLUGINSDIR\TeleportationCam-Camera.exe "${CAMERA_SETUP}"
  ClearErrors
  ExecShellWait "runas" "$PLUGINSDIR\TeleportationCam-Camera.exe" "" SW_HIDE $0
  ${If} ${Errors}
  ${OrIf} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "Chưa cài được camera ảo Teleportation Cam. Bạn có thể chạy lại bộ cài hoặc chọn OBS Virtual Camera trong ứng dụng." /SD IDOK
  ${EndIf}
  source_done:
SectionEnd

Section "Biểu tượng Teleportation Cam trên Desktop" SEC_DESKTOP
  CreateShortCut "$DESKTOP\Teleportation Cam.lnk" "$INSTDIR\TeleportationCam.exe" "" "$INSTDIR\TeleportationCam.exe"
SectionEnd

Section /o "Khởi động cùng Windows (không bật webcam)" SEC_STARTUP
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Teleportation Cam" '$\"$INSTDIR\TeleportationCam.exe$\" --tray'
SectionEnd

Section -StartupPreference
  ${IfNot} ${SectionIsSelected} ${SEC_STARTUP}
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Teleportation Cam"
  ${EndIf}
SectionEnd

Function .onInit
  SetShellVarContext current
  SetRegView 64
  ${IfNot} ${AtLeastBuild} 22000
    SectionSetFlags ${SEC_VCAM} 0
    SectionSetText ${SEC_VCAM} ""
  ${EndIf}
  ; Preselect the user's existing startup preference on both upgrade paths.
  ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Teleportation Cam"
  ${If} $0 != ""
    !insertmacro SelectSection ${SEC_STARTUP}
  ${EndIf}
  ReadRegStr $0 HKCU "Software\AnimeCamFX\Installer" "InstallLocation"
  ${GetFileName} "$0" $1
  StrCmp $1 "AnimeCamFX" 0 done
  IfFileExists "$0\AnimeCamFX.exe" 0 done
  ClearErrors
  FileOpen $1 "$0\animecam-install.id" r
  IfErrors done
  FileRead $1 $2
  FileClose $1
  StrCmp $2 "AnimeCamFX-owned-install-v1$\r$\n" 0 done
  StrCpy $LegacyDir $0
  ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AnimeCamFX"
  ${If} $0 != ""
    !insertmacro SelectSection ${SEC_STARTUP}
  ${EndIf}
  done:
FunctionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_APP} "Cài ứng dụng độc lập, mô hình AI, âm thanh và trình gỡ cài đặt. Không cần Python trên máy đích."
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_VCAM} "Thêm camera để dùng trực tiếp trong ứng dụng gọi video. Windows sẽ yêu cầu quyền quản trị."
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} "Bấm đúp biểu tượng để mở giao diện. Webcam chưa bật cho đến khi bạn yêu cầu."
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_STARTUP} "Chạy ứng dụng ở khay hệ thống khi đăng nhập Windows. Không tự bật webcam."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function un.onInit
  SetShellVarContext current
  SetRegView 64
  ; Before recursive removal, verify the exact registered install path and our
  ; marker. A moved uninstaller must never remove an unrelated directory.
  ReadRegStr $0 HKCU "Software\TeleportationCam\Installer" "InstallLocation"
  ${If} $0 == ""
  ${OrIf} $0 != $INSTDIR
    MessageBox MB_ICONSTOP "Không xác minh được thư mục cài đặt. Đã dừng gỡ cài đặt."
    Abort
  ${EndIf}
  ${GetFileName} "$INSTDIR" $0
  ${If} $0 != "TeleportationCam"
    Abort
  ${EndIf}
  ${If} $INSTDIR == $LOCALAPPDATA
  ${OrIf} $INSTDIR == $PROFILE
  ${OrIf} $INSTDIR == $WINDIR
  ${OrIf} $INSTDIR == $PROGRAMFILES
    Abort
  ${EndIf}
  ClearErrors
  FileOpen $1 "$INSTDIR\teleportationcam-install.id" r
  IfErrors unsafe_uninstall
  FileRead $1 $2
  FileClose $1
  StrCmp $2 "TeleportationCam-owned-install-v1$\r$\n" safe_uninstall
  unsafe_uninstall:
    MessageBox MB_ICONSTOP "Không tìm thấy dấu xác nhận thư mục Teleportation Cam. Đã dừng gỡ cài đặt."
    Abort
  safe_uninstall:
FunctionEnd

Section "Uninstall"
  ClearErrors
  Delete "$INSTDIR\TeleportationCam.exe"
  IfErrors busy_uninstall
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Teleportation Cam"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCam"
  DeleteRegKey HKCU "Software\TeleportationCam\Installer"
  Delete "$DESKTOP\Teleportation Cam.lnk"
  Delete "$SMPROGRAMS\Teleportation Cam\Teleportation Cam.lnk"
  Delete "$SMPROGRAMS\Teleportation Cam\Gỡ cài đặt.lnk"
  RMDir "$SMPROGRAMS\Teleportation Cam"
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\docs\VALIDATION.md"
  RMDir "$INSTDIR\docs"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\THIRD_PARTY_NOTICES.md"
  Delete "$INSTDIR\teleportationcam-install.id"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  ; User settings and logs are deliberately retained in AppData/HKCU.
  Goto uninstall_done
  busy_uninstall:
    MessageBox MB_OK|MB_ICONSTOP "Hãy chọn Thoát trong Teleportation Cam rồi gỡ cài đặt lại. Camera và ứng dụng vẫn đang chạy." /SD IDOK
    SetErrorLevel 2
  uninstall_done:
SectionEnd
