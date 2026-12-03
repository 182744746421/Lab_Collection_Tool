[Setup]
AppId={{8F3A2C11-9D4B-4F6E-8A21-5C7E9B3D1A02}
AppName=靶场工具
AppVersion=1.2.7
AppVerName=靶场工具 1.2.7
AppPublisher=Lab Collection Tool
AppPublisherURL=https://github.com/182744746421/Lab_Collection_Tool
AppSupportURL=https://github.com/182744746421/Lab_Collection_Tool
AppUpdatesURL=https://github.com/182744746421/Lab_Collection_Tool/releases
DefaultDirName={autopf}\靶场工具
DefaultGroupName=靶场工具
DisableProgramGroupPage=yes
OutputDir=发布
OutputBaseFilename=LabTool_v1.2.7_setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\靶场工具.exe
UninstallDisplayName=靶场工具
VersionInfoVersion=1.2.7.0
VersionInfoProductName=靶场工具
VersionInfoDescription=靶场工具 安装程序

[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked

[Files]
Source: "dist\靶场工具\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; 软件本体按普通用户权限运行，所以安装目录要给当前用户写权限
; （否则往 Program Files 里写 config.json / runtime / labs 会失败）
[Dirs]
Name: "{app}"; Permissions: users-modify
Name: "{app}\runtime"; Permissions: users-modify
Name: "{app}\labs"; Permissions: users-modify
Name: "{app}\cache"; Permissions: users-modify

[Icons]
Name: "{autoprograms}\靶场工具"; Filename: "{app}\靶场工具.exe"; Comment: "靶场集成工具"
Name: "{autodesktop}\靶场工具"; Filename: "{app}\靶场工具.exe"; Tasks: desktopicon; Comment: "靶场集成工具"

[Run]
Filename: "{app}\靶场工具.exe"; Description: "立即启动 靶场工具"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallDelete]
Type: filesandordirs; Name: "{app}\cache"
Type: filesandordirs; Name: "{app}\log"
Type: filesandordirs; Name: "{app}\data"


