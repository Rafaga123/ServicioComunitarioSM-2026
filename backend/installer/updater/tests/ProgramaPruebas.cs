using System;
using System.Collections.Generic;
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

  private static int Main()
  {
    try
    {
      Console.OutputEncoding = Encoding.UTF8;
    }
    catch { }

    try
    {
      ProbarExito();
      ProbarRollbackPorSalud();
      ProbarRollbackPorDependencias();
      ProbarMarcadorPendiente();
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
