Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
Name "Accosta ccà"
OutFile "${OUTPUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\Accosta ccà"
InstallDirRegKey HKCU "Software\AccostaCca\Installazione" "Cartella"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "Accosta ccà"
Icon "${APP_ICON}"
UninstallIcon "${APP_ICON}"
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=1040 "ProductName" "Accosta ccà"
VIAddVersionKey /LANG=1040 "FileDescription" "Installazione Accosta ccà"
VIAddVersionKey /LANG=1040 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=1040 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=1040 "LegalCopyright" "Accosta ccà"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Installa Accosta ccà"
!define MUI_WELCOMEPAGE_TEXT "Il programma include tutto il necessario per funzionare, senza installare Python.$\r$\n$\r$\nI dati vengono salvati separatamente dal programma. Gli aggiornamenti mantengono i dati già registrati."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${LICENSE_FILE}"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\AccostaCca.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Avvia Accosta ccà"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Italian"
Var NoLinks
Var NoRegister

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Questo pacchetto richiede Windows 10 o 11 a 64 bit."
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "Questo pacchetto richiede Windows 10 o 11."
    Abort
  ${EndIf}
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/NOLINKS" $R1
  ${IfNot} ${Errors}
    StrCpy $NoLinks "yes"
  ${EndIf}
  ClearErrors
  ${GetOptions} $R0 "/NOREGISTER" $R1
  ${IfNot} ${Errors}
    StrCpy $NoRegister "yes"
  ${EndIf}
FunctionEnd

Section "Programma"
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "${DIST_DIR}\*.*"
  FileOpen $0 "$INSTDIR\.garage-install" w
  FileWrite $0 "AccostaCca-${APP_VERSION}"
  FileClose $0
  WriteINIStr "$INSTDIR\.garage-mode.ini" "Install" "NoLinks" "$NoLinks"
  WriteINIStr "$INSTDIR\.garage-mode.ini" "Install" "NoRegister" "$NoRegister"
  WriteUninstaller "$INSTDIR\Disinstalla.exe"
  ${If} $NoLinks != "yes"
    CreateDirectory "$SMPROGRAMS\Accosta ccà"
    CreateShortcut "$SMPROGRAMS\Accosta ccà\Accosta ccà.lnk" "$INSTDIR\AccostaCca.exe"
    CreateShortcut "$DESKTOP\Accosta ccà.lnk" "$INSTDIR\AccostaCca.exe"
  ${EndIf}
  ${If} $NoRegister != "yes"
    WriteRegStr HKCU "Software\AccostaCca\Installazione" "Cartella" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "DisplayName" "Accosta ccà"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AccostaCca" '$\"$INSTDIR\AccostaCca.exe$\"'
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "Publisher" "Accosta ccà"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "UninstallString" '$\"$INSTDIR\Disinstalla.exe$\"'
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "NoModify" 1
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca" "NoRepair" 1
  ${EndIf}
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  IfFileExists "$INSTDIR\.garage-install" 0 unsafe
  IfFileExists "$INSTDIR\AccostaCca.exe" 0 unsafe
  ReadINIStr $NoLinks "$INSTDIR\.garage-mode.ini" "Install" "NoLinks"
  ReadINIStr $NoRegister "$INSTDIR\.garage-mode.ini" "Install" "NoRegister"
  Delete "$INSTDIR\AccostaCca.exe"
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\.garage-install"
  Delete "$INSTDIR\.garage-mode.ini"
  Delete "$INSTDIR\Disinstalla.exe"
  RMDir "$INSTDIR"
  ${If} $NoLinks != "yes"
    Delete "$DESKTOP\Accosta ccà.lnk"
    Delete "$SMPROGRAMS\Accosta ccà\Accosta ccà.lnk"
    RMDir "$SMPROGRAMS\Accosta ccà"
  ${EndIf}
  ${If} $NoRegister != "yes"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AccostaCca"
    DeleteRegKey HKCU "Software\AccostaCca\Installazione"
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AccostaCca"
  ${EndIf}
  Goto done
  unsafe:
    MessageBox MB_ICONSTOP "Cartella programma non riconosciuta. Disinstallazione interrotta."
    Abort
  done:
SectionEnd
