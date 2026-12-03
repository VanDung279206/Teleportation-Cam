Unicode true
!include "LogicLib.nsh"

Name "Teleportation Cam - Camera ao"
OutFile "${SOURCE_SETUP}"
InstallDir "$PROGRAMFILES64\Teleportation Cam Source"
RequestExecutionLevel admin
SilentInstall silent
ShowUninstDetails nevershow
Icon "..\assets\animecam.ico"
UninstallIcon "..\assets\animecam.ico"

!define CLSID "{C0F2C86A-F627-46FA-AC07-232557069F69}"
!define COMKEY "Software\Classes\CLSID\${CLSID}"
!define ARPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\TeleportationCamSource"

Section
  SetRegView 64
  ; Never load this COM server from a per-user or caller-specified directory.
  StrCpy $INSTDIR "$PROGRAMFILES64\Teleportation Cam Source"
  SetOutPath "$INSTDIR"
  ClearErrors
  File /oname=virtual_camera_source.dll "${SOURCE_DLL}"
  IfErrors failed
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors failed
  WriteRegStr HKLM "${COMKEY}\InprocServer32" "" "$INSTDIR\virtual_camera_source.dll"
  WriteRegStr HKLM "${COMKEY}\InprocServer32" "ThreadingModel" "Both"
  WriteRegStr HKLM "${ARPKEY}" "DisplayName" "Teleportation Cam - Windows Virtual Camera"
  WriteRegStr HKLM "${ARPKEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "${ARPKEY}" "Publisher" "Teleportation Cam"
  WriteRegStr HKLM "${ARPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKLM "${ARPKEY}" "NoModify" 1
  WriteRegDWORD HKLM "${ARPKEY}" "NoRepair" 1
  IfErrors failed
  Goto done
  failed:
    SetErrorLevel 2
  done:
SectionEnd

Section "Uninstall"
  SetRegView 64
  StrCpy $INSTDIR "$PROGRAMFILES64\Teleportation Cam Source"
  ClearErrors
  Delete "$INSTDIR\virtual_camera_source.dll"
  IfErrors busy
  DeleteRegKey HKLM "${COMKEY}"
  DeleteRegKey HKLM "${ARPKEY}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Goto done
  busy:
    MessageBox MB_OK|MB_ICONSTOP "Close Teleportation Cam and apps using the camera, then retry." /SD IDOK
    SetErrorLevel 2
  done:
SectionEnd
