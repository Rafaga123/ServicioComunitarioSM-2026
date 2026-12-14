; Instalador del Servicio Comunitario SM.
; Compilar desde backend/installer con: iscc servicio-comunitario.iss
; El payload offline se genera antes con build_release.ps1.

#define AppName "Servicio Comunitario SM"
; build_release.ps1 pasa la versión real desde backend/VERSION con /DAppVersion.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef AppCommit
  #define AppCommit ""
#endif
#define AppPublisher "Unidad Educativa Privada Santa Marta"
#define DefaultDataDir "C:\ServicioComunitario\datos"
#define ServiceId "servicio-comunitario-sm"

; El icono de bandeja es un EXE propio (aparece con nombre en el Administrador
; de tareas). Si no se pudo compilar, se usa el script de PowerShell.
#if FileExists('payload\ServicioComunitarioBandeja.exe')
  #define BandejaExe '{app}\ServicioComunitarioBandeja.exe'
  #define BandejaArgs '"{code:GetDataDir}"'
#else
  #define BandejaExe '{sys}\WindowsPowerShell\v1.0\powershell.exe'
  #define BandejaArgs '"-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""{app}\tools\bandeja.ps1"" ""{code:GetDataDir}"""'
#endif

[Setup]
AppId={{DDCF3808-CEF1-473C-B076-898922F63E24}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\ServicioComunitario
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
#if FileExists('payload\logo_santa_marta.ico')
SetupIconFile=payload\logo_santa_marta.ico
#endif
UninstallDisplayIcon={app}\app\assets\logo_santa_marta.ico
ChangesAssociations=no

[Languages]
Name: Spanish; MessagesFile: "compiler:Languages\Spanish.isl"

[Registry]
Root: HKLM; Subkey: Software\ServicioComunitario; ValueType: string; ValueName: DataDir; ValueData: {code:GetDataDir}; Flags: uninsdeletevalue uninsdeletekeyifempty
Root: HKLM; Subkey: Software\ServicioComunitario; ValueType: string; ValueName: AppDir; ValueData: {app}\app; Flags: uninsdeletevalue uninsdeletekeyifempty

[Files]
; El código va directamente en {app}\app (sin un segundo nivel "app").
; build_release.ps1 ya limpió __pycache__ y compiló la SPA en app\static.
Source: ..\app\*; DestDir: {app}\app; Flags: recursesubdirs createallsubdirs ignoreversion
; El cargador USB (delgado) importa scripts.cargar_datos_prueba desde la app
; instalada, así que se empaquetan solo los .py. Las nóminas (SQL/JSON) siguen
; viajando en el USB y no se copian al servidor.
Source: ..\scripts\*.py; DestDir: {app}\app\scripts; Flags: ignoreversion
Source: ..\requirements.txt; DestDir: {app}\app; Flags: ignoreversion

; El configurador y su plantilla se copian a la misma estructura que espera el script.
Source: ..\installer\tools\configurar_instalacion.py; DestDir: {app}\app\installer\tools; Flags: ignoreversion
Source: winsw\servicio-comunitario.xml; DestDir: {app}\app\installer\winsw; Flags: ignoreversion

; Payload offline generado por build_release.ps1.
Source: payload\python\*; DestDir: {app}\python; Flags: recursesubdirs createallsubdirs ignoreversion
Source: payload\wheels\*; DestDir: {app}\wheels; Flags: recursesubdirs ignoreversion
Source: payload\WinSW.NET4.exe; DestDir: {app}; Flags: ignoreversion
Source: payload\ServicioComunitarioBandeja.exe; DestDir: {app}; Flags: ignoreversion skipifsourcedoesntexist
Source: payload\logo_santa_marta.ico; DestDir: {app}\app\assets; Flags: ignoreversion skipifsourcedoesntexist
Source: tools\abrir.cmd; DestDir: {app}\tools; Flags: ignoreversion
Source: tools\bandeja.ps1; DestDir: {app}\tools; Flags: ignoreversion
Source: tools\permisos_servicio.ps1; DestDir: {app}\tools; Flags: ignoreversion

[Icons]
Name: {group}\Servicio Comunitario; Filename: {app}\tools\abrir.cmd; Parameters: "{code:GetDataDir}"; Comment: Abre el sistema en el navegador; IconFilename: {app}\app\assets\logo_santa_marta.ico; IconIndex: 0
Name: {autodesktop}\Servicio Comunitario; Filename: {app}\tools\abrir.cmd; Parameters: "{code:GetDataDir}"; Comment: Abre el sistema en el navegador; IconFilename: {app}\app\assets\logo_santa_marta.ico; IconIndex: 0
Name: {commonstartup}\Servicio Comunitario (bandeja); Filename: {#BandejaExe}; Parameters: {#BandejaArgs}; Comment: Controla el servicio desde la bandeja; IconFilename: {app}\app\assets\logo_santa_marta.ico; IconIndex: 0
Name: {group}\Estado del servicio; Filename: {sys}\services.msc; Comment: Ver el servicio de Windows; IconFilename: {app}\app\assets\logo_santa_marta.ico; IconIndex: 0
Name: {group}\Desinstalar; Filename: {uninstallexe}; IconFilename: {app}\app\assets\logo_santa_marta.ico; IconIndex: 0

[Run]
; abrir.cmd ya se encarga de arrancar/reabrir la bandeja; no se agrega otra
; entrada [Run] para la bandeja o se abrirían dos iconos al instalar.
; runasoriginaluser evita que el icono y el navegador queden elevados.
Filename: {app}\tools\abrir.cmd; Parameters: "{code:GetDataDir}"; Description: Abrir Servicio Comunitario; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
; Cerramos el icono antes de borrar el EXE (si no, queda en la bandeja).
Filename: {sys}\taskkill.exe; Parameters: "/IM ServicioComunitarioBandeja.exe /F"; Flags: skipifdoesntexist runhidden; RunOnceId: kill-bandeja
; WinSW busca WinSW.NET4.xml junto al ejecutable e ignora la ruta pasada como argumento.
Filename: {app}\WinSW.NET4.exe; Parameters: "stop"; Flags: runhidden; RunOnceId: stop-servicio
Filename: {app}\WinSW.NET4.exe; Parameters: "uninstall"; Flags: runhidden; RunOnceId: uninstall-servicio

[Code]
var
  DataDirPage: TInputDirWizardPage;
  DbPage: TInputQueryWizardPage;
  TailscalePage: TInputQueryWizardPage;
  AdminPage: TInputQueryWizardPage;
  DatosDirParaBorrar: String;

function GetDataDir(Param: String): String;
begin
  if Assigned(DataDirPage) then
    Result := DataDirPage.Values[0]
  else
    Result := ExpandConstant('{#DefaultDataDir}');
end;

function ServicioExiste: Boolean;
var
  Codigo: Integer;
begin
  Result := False;
  if not FileExists(ExpandConstant('{sys}\sc.exe')) then Exit;
  Result := Exec(
    ExpandConstant('{sys}\sc.exe'),
    'query {#ServiceId}',
    '', SW_HIDE, ewWaitUntilTerminated, Codigo
  ) and (Codigo = 0);
end;

function Reemplazar(Texto, Viejo, Nuevo: String): String;
var
  Cola, Resultado: String;
  Posicion, Desde: Integer;
begin
  Resultado := '';
  Desde := 1;
  while Desde <= Length(Texto) do
  begin
    Cola := Copy(Texto, Desde, Length(Texto) - Desde + 1);
    Posicion := Pos(Viejo, Cola);
    if Posicion = 0 then
    begin
      Resultado := Resultado + Cola;
      Break;
    end;
    Resultado := Resultado + Copy(Cola, 1, Posicion - 1) + Nuevo;
    Desde := Desde + Posicion - 1 + Length(Viejo);
  end;
  Result := Resultado;
end;

function JsonQuote(Valor: String): String;
begin
  Result := Reemplazar(Valor, '\', '\\');
  Result := Reemplazar(Result, '"', '\"');
  Result := '"' + Result + '"';
end;

procedure InitializeWizard;
begin
  DataDirPage := CreateInputDirPage(
    wpSelectDir, 'Datos del sistema',
    '¿Dónde se guardarán la configuración y los archivos?',
    'Esta carpeta se conserva al actualizar o desinstalar. No debe quedar dentro de Archivos de programa.',
    False, 'Nueva carpeta');
  DataDirPage.Add('Carpeta de datos:');
  DataDirPage.Values[0] := ExpandConstant('{#DefaultDataDir}');

  DbPage := CreateInputQueryPage(
    wpSelectDir, 'PostgreSQL',
    'Conexión con la base de datos',
    'PostgreSQL ya debe estar corriendo como servicio de Windows. La clave de postgres solo se usa para crear el rol de la aplicación.');
  DbPage.Add('Host:', False);
  DbPage.Add('Puerto:', False);
  DbPage.Add('Base de datos:', False);
  DbPage.Add('Usuario administrador:', False);
  DbPage.Add('Contraseña del administrador:', True);
  DbPage.Values[0] := '127.0.0.1';
  DbPage.Values[1] := '5432';
  DbPage.Values[2] := 'database';
  DbPage.Values[3] := 'postgres';

  TailscalePage := CreateInputQueryPage(
    wpSelectDir, 'Tailscale',
    'Identidad del servidor',
    'Si se dejan vacíos, se detectan automáticamente con tailscale.exe en el equipo servidor.');
  TailscalePage.Add('Nombre MagicDNS (ej. servidor-servicio):', False);
  TailscalePage.Add('IP de Tailscale (ej. 100.x.y.z):', False);

  AdminPage := CreateInputQueryPage(
    wpSelectDir, 'Administrador inicial',
    'Cuenta con la que se ingresará al sistema',
    'Si ya existe un administrador, este paso se omite solo.');
  AdminPage.Add('Usuario:', False);
  AdminPage.Add('Clave:', True);
  AdminPage.Values[0] := 'admin';
end;

procedure EscribirConfig(Archivo: String);
var
  Lineas: TStringList;
begin
  Lineas := TStringList.Create;
  try
    Lineas.Add('{');
    Lineas.Add('  "datos_dir": ' + JsonQuote(GetDataDir('')) + ',');
    Lineas.Add('  "app_dir": ' + JsonQuote(ExpandConstant('{app}\app')) + ',');
    Lineas.Add('  "postgres_admin_user": ' + JsonQuote(DbPage.Values[3]) + ',');
    Lineas.Add('  "postgres_admin_password": ' + JsonQuote(DbPage.Values[4]) + ',');
    Lineas.Add('  "postgres_host": ' + JsonQuote(DbPage.Values[0]) + ',');
    Lineas.Add('  "postgres_port": ' + DbPage.Values[1] + ',');
    Lineas.Add('  "postgres_db": ' + JsonQuote(DbPage.Values[2]) + ',');
    Lineas.Add('  "admin_usuario": ' + JsonQuote(AdminPage.Values[0]) + ',');
    Lineas.Add('  "admin_clave": ' + JsonQuote(AdminPage.Values[1]) + ',');
    Lineas.Add('  "servicio_hostname": ' + JsonQuote(TailscalePage.Values[0]) + ',');
    Lineas.Add('  "servicio_ip": ' + JsonQuote(TailscalePage.Values[1]) + ',');
    Lineas.Add('  "log_level": "info"');
    Lineas.Add('}');
    Lineas.SaveToFile(Archivo);
  finally
    Lineas.Free;
  end;
end;

procedure EscribirVersion(DatosDir: String);
var
  Lineas: TStringList;
  Ruta: String;
begin
  Ruta := AddBackslash(DatosDir) + 'version.json';
  Lineas := TStringList.Create;
  try
    Lineas.Add('{');
    Lineas.Add('  "version": ' + JsonQuote('{#AppVersion}') + ',');
    Lineas.Add('  "commit": ' + JsonQuote('{#AppCommit}') + ',');
    Lineas.Add('  "fecha": ' + JsonQuote(GetDateTimeString('yyyy-mm-dd', '-', ':')) + ',');
    Lineas.Add('  "instalado_en": ' + JsonQuote(GetDateTimeString('yyyy-mm-dd hh:nn:ss', '-', ':')) + ',');
    Lineas.Add('  "app_dir": ' + JsonQuote(ExpandConstant('{app}\app')) + ',');
    Lineas.Add('  "datos_dir": ' + JsonQuote(DatosDir) + ',');
    Lineas.Add('  "origen": "instalador"');
    Lineas.Add('}');
    Lineas.SaveToFile(Ruta);
  finally
    Lineas.Free;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Codigo: Integer;
  ArchivoConfig: String;
  RutaXml: String;
  RutaXmlGenerada: String;
  PythonBase: String;
  PythonVenv: String;
  DatosDir: String;
begin
  // WinSW 2.x exige el XML junto al exe con el mismo nombre base.
  RutaXml := ExpandConstant('{app}\WinSW.NET4.xml');
  RutaXmlGenerada := ExpandConstant('{app}\app\servicio-comunitario.xml');

  if CurStep = ssInstall then
  begin
    // Cerramos un icono viejo para poder reemplazar el EXE en actualizaciones.
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM ServicioComunitarioBandeja.exe /F',
      '', SW_HIDE, ewWaitUntilTerminated, Codigo);

    if ServicioExiste then
      Exec(ExpandConstant('{app}\WinSW.NET4.exe'), 'stop',
        '', SW_HIDE, ewWaitUntilTerminated, Codigo);
    if DirExists(ExpandConstant('{app}\app\static')) then
      DelTree(ExpandConstant('{app}\app\static'), True, True, True);
  end;

  if CurStep = ssPostInstall then
  begin
    DatosDir := GetDataDir('');
    ForceDirectories(DatosDir);
    ArchivoConfig := AddBackslash(GetTempDir) + 'servicio-comunitario-config.json';
    EscribirConfig(ArchivoConfig);

    PythonBase := ExpandConstant('{app}\python\python.exe');
    PythonVenv := ExpandConstant('{app}\app\.venv\Scripts\python.exe');

    if not FileExists(PythonVenv) then
    begin
      Exec(PythonBase, '-m venv "' + ExpandConstant('{app}\app\.venv') + '"',
        ExpandConstant('{app}\app'), SW_HIDE, ewWaitUntilTerminated, Codigo);
      if (Codigo <> 0) or (not FileExists(PythonVenv)) then
      begin
        MsgBox('No se pudo crear el entorno virtual de Python.', mbError, MB_OK);
        Abort();
      end;
    end;

    Exec(PythonVenv,
      '-m pip install --no-index --no-deps --find-links "' + ExpandConstant('{app}\wheels') +
      '" -r "' + ExpandConstant('{app}\app\requirements.txt') + '"',
      ExpandConstant('{app}\app'), SW_HIDE, ewWaitUntilTerminated, Codigo);
    if Codigo <> 0 then
    begin
      MsgBox('No se pudieron instalar las dependencias offline.', mbError, MB_OK);
      Abort();
    end;

    Exec(PythonVenv,
      '"' + ExpandConstant('{app}\app\installer\tools\configurar_instalacion.py') +
      '" --config "' + ArchivoConfig + '"',
      ExpandConstant('{app}\app'), SW_HIDE, ewWaitUntilTerminated, Codigo);
    DeleteFile(ArchivoConfig);
    if Codigo <> 0 then
    begin
      MsgBox('La configuración inicial falló. Revisá los datos de PostgreSQL.', mbError, MB_OK);
      Abort();
    end;

    EscribirVersion(DatosDir);

    if not CopyFile(RutaXmlGenerada, RutaXml, False) then
    begin
      MsgBox('No se pudo copiar la configuración del servicio de Windows.', mbError, MB_OK);
      Abort();
    end;

    if not ServicioExiste then
      Exec(ExpandConstant('{app}\WinSW.NET4.exe'), 'install',
        '', SW_HIDE, ewWaitUntilTerminated, Codigo);

    Exec(ExpandConstant('{app}\WinSW.NET4.exe'), 'start',
      '', SW_HIDE, ewWaitUntilTerminated, Codigo);

    // Permite detener/iniciar el servicio desde el icono de bandeja sin elevación.
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy Bypass -File "' +
      ExpandConstant('{app}\tools\permisos_servicio.ps1') + '"',
      '', SW_HIDE, ewWaitUntilTerminated, Codigo);
    if Codigo <> 0 then
      MsgBox('No se pudieron configurar los permisos del icono de bandeja.', mbError, MB_OK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RegQueryStringValue(HKLM, 'Software\ServicioComunitario', 'DataDir', DatosDirParaBorrar);

  if CurUninstallStep = usPostUninstall then
  begin
    if (DatosDirParaBorrar <> '') and DirExists(DatosDirParaBorrar) then
      if MsgBox('¿Borrar también la carpeta de datos?' + #13#10 +
        DatosDirParaBorrar + #13#10 +
        'Incluye el .env, los PDFs y los adjuntos.',
        mbConfirmation, MB_YESNO) = IDYES then
        DelTree(DatosDirParaBorrar, True, True, True);
  end;
end;
