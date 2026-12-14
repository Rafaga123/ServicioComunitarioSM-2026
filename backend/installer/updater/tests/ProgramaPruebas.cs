using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Text;
using ServicioComunitario.Actualizador;

// Pruebas del motor de actualización sin servicio real ni permisos de
// administrador. Se compilan junto con los .cs de backend/installer/updater.
internal sealed class FakeServicio : IControlServicio
{
  public bool EnMarcha = true;
  public bool Existe() { return true; }
  public string Estado() { return EnMarcha ? "Running" : "Stopped"; }
  public bool EnEjecucion() { return EnMarcha; }
  public void Detener(TimeSpan timeout) { EnMarcha = false; }
  public void Iniciar(TimeSpan timeout) { EnMarcha = true; }
}

internal sealed class FakeSalud : IVerificadorSalud
{
  public int FallosRestantes;
  public string UltimaUrl;

  public void Esperar(string url)
  {
    UltimaUrl = url;
    if (FallosRestantes > 0)
    {
      FallosRestantes--;
      throw new TimeoutException("fallo simulado de salud");
    }
  }
}

internal static class TestHarness
{
  private static readonly List<string> Temporales = new List<string>();
  private static readonly List<string> Uniones = new List<string>();

  private static string _payloadReal;
  private static string _manifiestoReal;

  private static int Main(string[] args)
  {
    try
    {
      Console.OutputEncoding = Encoding.UTF8;
    }
    catch { }

    if (args.Length >= 2)
    {
      _payloadReal = args[0];
      _manifiestoReal = args[1];
    }

    try
    {
      ProbarExito();
      ProbarRollbackPorSalud();
      ProbarRollbackPorDependencias();
      ProbarMarcadorPendiente();
      ProbarPayloadDanado();
      ProbarPayloadReal();
      ProbarDependenciasReales();
      Console.WriteLine("AUTOPRUEBA OK");
      return 0;
    }
    catch (Exception error)
    {
      Console.WriteLine("AUTOPRUEBA FALLIDA: " + error);
      return 1;
    }
    finally
    {
      foreach (var union in Uniones)
      {
        try { QuitarUnion(union); } catch { }
      }
      foreach (var ruta in Temporales)
      {
        try { if (Directory.Exists(ruta)) Directory.Delete(ruta, true); } catch { }
      }
    }
  }

  private sealed class Escenario
  {
    public string Base;
    public string App;
    public string Datos;
    public Instalacion Instalacion;
    public Manifiesto Manifiesto;
    public string Payload;
    public Registro Log;
    public FakeServicio Servicio = new FakeServicio();
    public FakeSalud Salud = new FakeSalud();
  }

  private static Escenario CrearEscenario(string requisitosNuevos)
  {
    var baseDir = Path.Combine(Path.GetTempPath(), "sc-motor-" + Guid.NewGuid().ToString("N"));
    Temporales.Add(baseDir);

    var app = Path.Combine(baseDir, "app");
    var datos = Path.Combine(baseDir, "datos");
    Directory.CreateDirectory(Path.Combine(app, "models"));
    Directory.CreateDirectory(Path.Combine(app, "core"));
    Directory.CreateDirectory(Path.Combine(app, ".venv", "Scripts"));
    Directory.CreateDirectory(datos);

    Escribir(Path.Combine(app, "main.py"), "original");
    Escribir(Path.Combine(app, "requirements.txt"), "paquete==1.0");
    Escribir(Path.Combine(app, "models", "db.py"), "db");
    Escribir(Path.Combine(app, "models", "enums.py"), "enums");
    Escribir(Path.Combine(app, "core", "migraciones.py"), "migraciones");
    Escribir(Path.Combine(app, "core", "semilla.py"), "semilla");
    Escribir(Path.Combine(app, "servicio-comunitario.xml"), "generado");
    Escribir(Path.Combine(app, ".venv", "Scripts", "python.exe"), "fake");
    Escribir(Path.Combine(datos, ".env"), "SECRET_KEY=0123456789012345678901234567890123456789");
    Escribir(Path.Combine(datos, "acceso.txt"), "http://127.0.0.1:8000");
    Escribir(Path.Combine(datos, "version.json"), "{\"version\":\"1.0.0\"}");

    List<string> errores;
    var instalacion = Instalacion.Detectar(app, datos, out errores);
    if (errores.Count > 0)
      throw new Exception("Detección: " + string.Join("; ", errores.ToArray()));

    var staging = Path.Combine(baseDir, "staging");
    Directory.CreateDirectory(Path.Combine(staging, "app"));
    Escribir(Path.Combine(staging, "app", "main.py"), "payload");
    Escribir(Path.Combine(staging, "app", "requirements.txt"), requisitosNuevos);
    Escribir(Path.Combine(staging, "app", "models", "db.py"), "db");
    Escribir(Path.Combine(staging, "app", "models", "enums.py"), "enums");
    Escribir(Path.Combine(staging, "app", "core", "migraciones.py"), "migraciones");
    Escribir(Path.Combine(staging, "app", "core", "semilla.py"), "semilla");

    var payload = Path.Combine(baseDir, "payload.zip");
    ZipFile.CreateFromDirectory(staging, payload);

    var manifiesto = new Manifiesto
    {
      Formato = 1,
      Version = "1.1.0",
      VersionMinima = "1.0.0",
      BaseDatos = "none",
      Python = "3.11",
      Health = "/health",
      EnvRequerido = new string[0],
      HashImpactoBaseDatos = instalacion.HashImpactoBaseDatos(),
      HashRequirements = Utilidades.HashSha256(Path.Combine(staging, "app", "requirements.txt")),
      HashPayload = Utilidades.HashSha256(payload)
    };
    manifiesto.Validar();

    return new Escenario
    {
      Base = baseDir,
      App = app,
      Datos = datos,
      Instalacion = instalacion,
      Manifiesto = manifiesto,
      Payload = payload,
      Log = new Registro(datos, manifiesto.Version)
    };
  }

  private static void ProbarExito()
  {
    var e = CrearEscenario("paquete==1.0");
    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, e.Payload, e.Log,
      e.Servicio, e.Salud, true);
    aplicador.Aplicar();

    Igual("payload", File.ReadAllText(Path.Combine(e.App, "main.py")), "código nuevo");
    Contiene("1.1.0", File.ReadAllText(Path.Combine(e.Datos, "version.json")), "version.json");
    Igual("1.1.0", e.Instalacion.VersionInstalada(), "versión detectada");
    if (File.Exists(Path.Combine(e.Datos, "actualizacion-en-progreso.json")))
      throw new Exception("El marcador no se eliminó.");
    if (!e.Servicio.EnMarcha)
      throw new Exception("El servicio quedó detenido.");
    if (!Directory.Exists(Path.Combine(e.App, ".venv")))
      throw new Exception("Se perdió el entorno virtual.");
    Igual("generado", File.ReadAllText(Path.Combine(e.App, "servicio-comunitario.xml")),
      "XML del servicio");
    if (e.Salud.UltimaUrl != "http://127.0.0.1:8000/health")
      throw new Exception("URL de health inesperada: " + e.Salud.UltimaUrl);

    var backups = Directory.GetDirectories(Path.Combine(e.Datos, "backups"));
    if (backups.Length != 1)
      throw new Exception("Se esperaba un respaldo y hay " + backups.Length + ".");
    Igual("original", File.ReadAllText(Path.Combine(backups[0], "app", "main.py")), "respaldo");

    Console.WriteLine("  OK: actualización exitosa");
  }

  private static void ProbarRollbackPorSalud()
  {
    var e = CrearEscenario("paquete==1.0");
    e.Salud.FallosRestantes = 1;

    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, e.Payload, e.Log,
      e.Servicio, e.Salud, true);

    try
    {
      aplicador.Aplicar();
      throw new Exception("Se esperaba que la actualización fallara por salud.");
    }
    catch (ActualizacionFallidaException error)
    {
      Contiene("restauró automáticamente", error.Message, "mensaje de rollback");
    }

    Igual("original", File.ReadAllText(Path.Combine(e.App, "main.py")), "código restaurado");
    Contiene("1.0.0", File.ReadAllText(Path.Combine(e.Datos, "version.json")), "version restaurada");
    if (File.Exists(Path.Combine(e.Datos, "actualizacion-en-progreso.json")))
      throw new Exception("El marcador no se eliminó tras el rollback.");
    if (!e.Servicio.EnMarcha)
      throw new Exception("El servicio quedó detenido tras el rollback.");
    if (Directory.Exists(Path.Combine(e.App, ".venv-anterior")) ||
        Directory.Exists(Path.Combine(e.App, ".venv-nuevo")))
      throw new Exception("Quedaron entornos virtuales temporales.");

    Console.WriteLine("  OK: rollback por health check");
  }

  private static void ProbarRollbackPorDependencias()
  {
    var e = CrearEscenario("paquete==2.0");

    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, e.Payload, e.Log,
      e.Servicio, e.Salud, true);

    try
    {
      aplicador.Aplicar();
      throw new Exception("Se esperaba que faltaran los wheels.");
    }
    catch (ActualizacionFallidaException error)
    {
      Contiene("restauró automáticamente", error.Message, "mensaje de rollback");
    }

    Igual("original", File.ReadAllText(Path.Combine(e.App, "main.py")), "código restaurado");
    Igual("paquete==1.0", File.ReadAllText(Path.Combine(e.App, "requirements.txt")), "requirements restaurados");
    Igual("generado", File.ReadAllText(Path.Combine(e.App, "servicio-comunitario.xml")),
      "XML del servicio tras rollback");
    if (!e.Servicio.EnMarcha)
      throw new Exception("El servicio quedó detenido.");

    Console.WriteLine("  OK: rollback por dependencias sin wheels");
  }

  private static void ProbarMarcadorPendiente()
  {
    var e = CrearEscenario("paquete==1.0");
    Escribir(Path.Combine(e.Datos, "actualizacion-en-progreso.json"), "{}");

    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, e.Payload, e.Log,
      e.Servicio, e.Salud, true);

    try
    {
      aplicador.Aplicar();
      throw new Exception("Se esperaba que rechazara un marcador pendiente.");
    }
    catch (InvalidOperationException error)
    {
      Contiene("actualización pendiente", error.Message, "mensaje de marcador");
    }

    Igual("original", File.ReadAllText(Path.Combine(e.App, "main.py")), "código intacto");
    Console.WriteLine("  OK: marcador pendiente rechazado");
  }

  private static void ProbarPayloadDanado()
  {
    var e = CrearEscenario("paquete==1.0");
    e.Manifiesto.HashPayload = new string('0', 64);

    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, e.Payload, e.Log,
      e.Servicio, e.Salud, true);

    try
    {
      aplicador.Aplicar();
      throw new Exception("Se esperaba que rechazara un payload alterado.");
    }
    catch (InvalidOperationException error)
    {
      Contiene("payload está dañado", error.Message, "mensaje de payload alterado");
    }

    Igual("original", File.ReadAllText(Path.Combine(e.App, "main.py")), "código intacto");
    if (Directory.Exists(Path.Combine(e.Datos, "backups")))
      throw new Exception("Se creó un respaldo antes de validar el payload.");
    if (!e.Servicio.EnMarcha)
      throw new Exception("El servicio se detuvo sin haber aplicado nada.");

    Console.WriteLine("  OK: payload alterado rechazado");
  }

  private sealed class EscenarioReal
  {
    public string Base;
    public string App;
    public string Datos;
    public string AppPayload;
    public Instalacion Instalacion;
    public Manifiesto Manifiesto;
    public Registro Log;
    public FakeServicio Servicio = new FakeServicio();
    public FakeSalud Salud = new FakeSalud();
    public string EnvOriginal;
  }

  private static bool HayPayloadReal()
  {
    return !string.IsNullOrWhiteSpace(_payloadReal) &&
           !string.IsNullOrWhiteSpace(_manifiestoReal) &&
           File.Exists(_payloadReal) && File.Exists(_manifiestoReal);
  }

  private static EscenarioReal CrearEscenarioReal(string extraRequirements)
  {
    var manifiesto = Manifiesto.Cargar(_manifiestoReal);
    var baseDir = Path.Combine(Path.GetTempPath(), "sc-real-" + Guid.NewGuid().ToString("N"));
    Temporales.Add(baseDir);

    var extraido = Path.Combine(baseDir, "payload");
    ZipFile.ExtractToDirectory(_payloadReal, extraido);
    var appPayload = Path.Combine(extraido, "app");
    if (!File.Exists(Path.Combine(appPayload, "main.py")))
      throw new Exception("El payload real no contiene app/main.py.");

    var app = Path.Combine(baseDir, "instalacion", "app");
    Utilidades.CopiarDirectorio(appPayload, app, new string[0], new string[0]);

    // Marcas de la instalación anterior: deben desaparecer o conservarse según
    // corresponda después de aplicar.
    File.WriteAllText(Path.Combine(app, "main.py"), "codigo-anterior");
    Directory.CreateDirectory(Path.Combine(app, ".venv", "Scripts"));
    File.WriteAllText(Path.Combine(app, ".venv", "Scripts", "python.exe"), "fake");
    File.WriteAllText(Path.Combine(app, ".venv", "marca.txt"), "entorno-anterior");
    File.WriteAllText(Path.Combine(app, "servicio-comunitario.xml"), "xml-propio");
    if (extraRequirements != null)
      File.AppendAllText(Path.Combine(app, "requirements.txt"), extraRequirements);

    var datos = Path.Combine(baseDir, "instalacion", "datos");
    Directory.CreateDirectory(datos);
    var env = new StringBuilder();
    foreach (var clave in manifiesto.EnvRequerido)
      env.AppendLine(clave + "=valor-prueba");
    File.WriteAllText(Path.Combine(datos, ".env"), env.ToString());
    File.WriteAllText(Path.Combine(datos, "acceso.txt"), "http://127.0.0.1:8000");
    File.WriteAllText(Path.Combine(datos, "version.json"), "{\"version\":\"1.0.0\"}");
    Directory.CreateDirectory(Path.Combine(datos, "adjuntos"));
    File.WriteAllText(Path.Combine(datos, "adjuntos", "adjunto.txt"), "adjunto-intacto");

    List<string> errores;
    var instalacion = Instalacion.Detectar(app, datos, out errores);
    if (errores.Count > 0)
      throw new Exception("Detección real: " + string.Join("; ", errores.ToArray()));

    return new EscenarioReal
    {
      Base = baseDir,
      App = app,
      Datos = datos,
      AppPayload = appPayload,
      Instalacion = instalacion,
      Manifiesto = manifiesto,
      Log = new Registro(datos, manifiesto.Version),
      EnvOriginal = File.ReadAllText(Path.Combine(datos, ".env"))
    };
  }

  private static void ProbarPayloadReal()
  {
    if (!HayPayloadReal())
    {
      Console.WriteLine("  OMITIDA: payload real (generá el payload con build_updater.ps1 -ArmarPayload)");
      return;
    }

    var e = CrearEscenarioReal(null);

    // Estas son exactamente las comparaciones que hace el preflight.
    Igual(e.Manifiesto.HashImpactoBaseDatos, e.Instalacion.HashImpactoBaseDatos(),
      "hash de impacto de base de datos");
    Igual(e.Manifiesto.HashRequirements, e.Instalacion.HashRequirements(),
      "hash de requirements.txt");

    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, _payloadReal, e.Log,
      e.Servicio, e.Salud, true);
    aplicador.Aplicar();

    Igual(File.ReadAllText(Path.Combine(e.AppPayload, "main.py")),
      File.ReadAllText(Path.Combine(e.App, "main.py")), "main.py del payload real");
    Igual(File.ReadAllText(Path.Combine(e.AppPayload, "static", "index.html")),
      File.ReadAllText(Path.Combine(e.App, "static", "index.html")), "SPA del payload real");
    Igual("entorno-anterior", File.ReadAllText(Path.Combine(e.App, ".venv", "marca.txt")),
      ".venv preservado");
    Igual("xml-propio", File.ReadAllText(Path.Combine(e.App, "servicio-comunitario.xml")),
      "XML del servicio preservado");
    Igual(e.EnvOriginal, File.ReadAllText(Path.Combine(e.Datos, ".env")), ".env intacto");
    Igual("adjunto-intacto", File.ReadAllText(Path.Combine(e.Datos, "adjuntos", "adjunto.txt")),
      "adjuntos intactos");
    Igual(e.Manifiesto.Version, e.Instalacion.VersionInstalada(), "versión instalada");
    Contiene(e.Manifiesto.Version, File.ReadAllText(Path.Combine(e.Datos, "version.json")),
      "version.json actualizado");

    if (!e.Servicio.EnMarcha) throw new Exception("El servicio quedó detenido.");
    if (File.Exists(Path.Combine(e.Datos, "actualizacion-en-progreso.json")))
      throw new Exception("El marcador no se eliminó.");
    if (Directory.Exists(Path.Combine(e.App, ".venv-nuevo")) ||
        Directory.Exists(Path.Combine(e.App, ".venv-anterior")))
      throw new Exception("Quedaron entornos virtuales temporales.");

    var backups = Directory.GetDirectories(Path.Combine(e.Datos, "backups"));
    if (backups.Length != 1) throw new Exception("Se esperaba un respaldo y hay " + backups.Length + ".");
    Igual("codigo-anterior", File.ReadAllText(Path.Combine(backups[0], "app", "main.py")),
      "respaldo del código anterior");

    var archivos = Directory.GetFiles(e.App, "*", SearchOption.AllDirectories).Length;
    if (archivos < 100)
      throw new Exception("La aplicación quedó con muy pocos archivos: " + archivos + ".");
    if (e.Salud.UltimaUrl != "http://127.0.0.1:8000/health")
      throw new Exception("URL de health inesperada: " + e.Salud.UltimaUrl);

    Contiene("Actualización completada", File.ReadAllText(e.Log.Ruta), "registro de la actualización");

    Console.WriteLine("  OK: payload real aplicado (" + archivos + " archivos)");
  }

  private static void ProbarDependenciasReales()
  {
    if (!HayPayloadReal())
    {
      Console.WriteLine("  OMITIDA: dependencias con wheels (falta el payload real)");
      return;
    }

    var manifiesto = Manifiesto.Cargar(_manifiestoReal);
    if (!manifiesto.IncluyeWheels)
    {
      Console.WriteLine("  OMITIDA: dependencias con wheels (el payload no incluye wheels)");
      return;
    }

    var pythonBase = BuscarPython311();
    if (pythonBase == null)
    {
      Console.WriteLine("  OMITIDA: dependencias con wheels (no hay Python 3.11 local)");
      return;
    }

    var e = CrearEscenarioReal("\n# prueba de cambio de dependencias\n");
    if (string.Equals(e.Instalacion.HashRequirements(), manifiesto.HashRequirements,
          StringComparison.OrdinalIgnoreCase))
      throw new Exception("El escenario no logró cambiar requirements.txt.");

    var pythonInstalado = Path.Combine(e.Base, "instalacion", "python");
    if (!CrearUnion(pythonInstalado, pythonBase))
    {
      Console.WriteLine("  OMITIDA: dependencias con wheels (no se pudo enlazar Python)");
      return;
    }
    Uniones.Add(pythonInstalado);

    var aplicador = new Aplicador(e.Instalacion, e.Manifiesto, _payloadReal, e.Log,
      e.Servicio, e.Salud, true);
    aplicador.Aplicar();

    var pythonVenv = Path.Combine(e.App, ".venv", "Scripts", "python.exe");
    if (!File.Exists(pythonVenv))
      throw new Exception("No se creó el entorno virtual nuevo.");

    if (File.Exists(Path.Combine(e.App, ".venv", "marca.txt")))
      throw new Exception("No se intercambió el entorno virtual.");
    if (Directory.Exists(Path.Combine(e.App, ".venv-anterior")))
      throw new Exception("Quedó el entorno virtual anterior.");

    var salida = Utilidades.EjecutarYLeer(pythonVenv,
      "-c \"import fastapi, sqlalchemy, psycopg; print('imports ok')\"", 120000);
    Contiene("imports ok", salida, "importación de dependencias instaladas");
    Igual(manifiesto.Version, e.Instalacion.VersionInstalada(), "versión tras instalar wheels");
    if (!e.Servicio.EnMarcha) throw new Exception("El servicio quedó detenido.");

    Console.WriteLine("  OK: dependencias instaladas desde wheels reales");
  }

  private static string BuscarPython311()
  {
    var candidatos = new List<string>();
    var configurado = Environment.GetEnvironmentVariable("SC_PYTHON_BASE");
    if (!string.IsNullOrWhiteSpace(configurado)) candidatos.Add(configurado);

    var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    var programas = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
    candidatos.Add(Path.Combine(local, "Programs", "Python", "Python311"));
    candidatos.Add(Path.Combine(programas, "Python311"));
    candidatos.Add(@"C:\Python311");

    foreach (var carpeta in candidatos)
    {
      var exe = Path.Combine(carpeta, "python.exe");
      if (!File.Exists(exe)) continue;
      try
      {
        var version = Utilidades.EjecutarYLeer(exe, "-c \"import sys; print('%d.%d' % sys.version_info[:2])\"", 15000);
        if (version.StartsWith("3.11", StringComparison.Ordinal)) return carpeta;
      }
      catch { }
    }
    return null;
  }

  private static bool CrearUnion(string enlace, string destino)
  {
    try
    {
      Directory.CreateDirectory(Path.GetDirectoryName(enlace));
      var info = new ProcessStartInfo("cmd.exe",
        "/c mklink /J \"" + enlace + "\" \"" + destino + "\"")
      {
        UseShellExecute = false,
        CreateNoWindow = true,
        RedirectStandardOutput = true,
        RedirectStandardError = true
      };
      using (var proceso = Process.Start(info))
      {
        proceso.WaitForExit(15000);
        return proceso.ExitCode == 0 && Directory.Exists(enlace);
      }
    }
    catch
    {
      return false;
    }
  }

  private static void QuitarUnion(string enlace)
  {
    if (!Directory.Exists(enlace)) return;
    var info = new ProcessStartInfo("cmd.exe", "/c rmdir \"" + enlace + "\"")
    {
      UseShellExecute = false,
      CreateNoWindow = true,
      RedirectStandardOutput = true,
      RedirectStandardError = true
    };
    using (var proceso = Process.Start(info))
    {
      proceso.WaitForExit(15000);
    }
  }

  private static void Escribir(string ruta, string contenido)
  {
    Directory.CreateDirectory(Path.GetDirectoryName(ruta));
    File.WriteAllText(ruta, contenido);
  }

  private static void Igual(string esperado, string actual, string que)
  {
    if (esperado != actual)
      throw new Exception(que + ": se esperaba '" + esperado + "' y se obtuvo '" + actual + "'.");
  }

  private static void Contiene(string buscado, string texto, string que)
  {
    if (texto.IndexOf(buscado, StringComparison.Ordinal) < 0)
      throw new Exception(que + ": no contiene '" + buscado + "'. Texto: " + texto);
  }
}
