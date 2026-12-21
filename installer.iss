; Script de Instalação para o MailVault Viewer com Ícone Personalizado
; Desenvolvido para compilação com Inno Setup 6.x

#define MyAppName "MailVault Viewer"
#define MyAppVersion "2.2.0"
#define MyAppPublisher "MailVault Viewer"
#define MyAppURL "https://github.com/AdrielTeodoro/mailvault-viewer"
#define MyAppExeName "MailVaultViewer.exe"

[Setup]
; Identificador exclusivo da aplicação
AppId={{9C3F7D2A-614B-4E8D-A215-8D47C9E1B504}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoDescription=Instalador do {#MyAppName} - Leitor Offline de E-mails

; Diretório padrão de instalação (C:\Program Files\MailVaultViewer)
DefaultDirName={autopf}\MailVaultViewer
DefaultGroupName={#MyAppName}
AllowNoIcons=yes

; Arquivo de saída e ícone do instalador
OutputDir=installer_output
OutputBaseFilename=Instalador_MailVaultViewer
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\{#MyAppExeName}

; Compressão moderna e rápida
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern

; Privilégios: permite ao usuário instalar para todos os usuários ou apenas para si
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

; Visual e apresentação
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Inclui todos os arquivos gerados pelo PyInstaller na pasta dist\MailVaultViewer
Source: "dist\MailVaultViewer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Inclui o ícone na pasta do aplicativo caso necessário
Source: "icone.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Atalho no Menu Iniciar com o ícone do aplicativo
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
; Atalho na Área de Trabalho com o ícone do aplicativo
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Opção para iniciar o aplicativo após a conclusão da instalação
Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Filename: "{app}\{#MyAppExeName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Limpeza de arquivos temporários e logs ao desinstalar
Type: filesandordirs; Name: "{localappdata}\MailVaultViewer\mailvault_viewer.log"
Type: filesandordirs; Name: "{localappdata}\MailVaultViewer\indexes"
Type: dirifempty; Name: "{localappdata}\MailVaultViewer"
