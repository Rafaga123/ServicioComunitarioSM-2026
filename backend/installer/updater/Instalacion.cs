using System;
using System.Collections.Generic;
using System.IO;
using System.ServiceProcess;
using Microsoft.Win32;

namespace ServicioComunitario.Actualizador
{
  /// <summary>
  /// Localiza la instalación existente y expone sus rutas y datos principales.
  /// No modifica nada: solo lee registro, archivos y el estado del servicio.
  /// </summary>
  public sealed class Instalacion
  {
    public const string IdServicio = "servicio-comunitario-sm";
    private const string ClaveRegistro = @"Software\ServicioComunitario";
    private const string ClaveDesinstalacion =
      @"Software\Microsoft\Windows\CurrentVersion\Uninstall\{DDCF3808-CEF1-473C-B076-898922F63E24}_is1";

    private readonly Dictionary<string, string> _env;

    public string DirectorioInstalacion { get; private set; }
    public string DirectorioApp { get; private set; }
    public string DirectorioDatos { get; private set; }
    public List<string> Avisos { get; private set; }

    public string PythonExe { get { return Path.Combine(DirectorioApp, ".venv", "Scripts", "python.exe"); } }
    public string EnvFile { get { return Path.Combine(DirectorioDatos, ".env"); } }
    public string AccesoFile { get { return Path.Combine(DirectorioDatos, "acceso.txt"); } }
    public string VersionFile { get { return Path.Combine(DirectorioDatos, "version.json"); } }
    public string RequirementsFile { get { return Path.Combine(DirectorioApp, "requirements.txt"); } }
    public Dictionary<string, string> Env { get { return _env; } }

    private Instalacion(string directorioInstalacion, string directorioApp, string directorioDatos,
      Dictionary<string, string> env, List<string> avisos)
    {
      DirectorioInstalacion = directorioInstalacion;
      DirectorioApp = directorioApp;
      DirectorioDatos = directorioDatos;
      _env = env;
      Avisos = avisos;
    }

    public static Instalacion Detectar(string appDirForzado, string datosDirForzado,
      out List<string> errores)
    {
      errores = new List<string>();
      var avisos = new List<string>();

      var appDir = appDirForzado;
      var datosDir = datosDirForzado;
      var installDir = "";

      if (string.IsNullOrWhiteSpace(appDir))
      {
        installDir = LeerRegistro(ClaveRegistro, "AppDir");
        if (string.IsNullOrWhiteSpace(installDir))
        {
          var location = LeerRegistro(ClaveDesinstalacion, "InstallLocation");
          if (!string.IsNullOrWhiteSpace(location))
            installDir = location.TrimEnd('\\', '/');
        }
        if (string.IsNullOrWhiteSpace(installDir))
          installDir = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            "ServicioComunitario");

        appDir = Path.Combine(installDir, "app");
      }
      else
      {
        appDir = appDir.TrimEnd('\\', '/');
        installDir = Directory.GetParent(appDir) != null
          ? Directory.GetParent(appDir).FullName
          : appDir;
      }

      if (string.IsNullOrWhiteSpace(datosDir))
      {
        datosDir = LeerRegistro(ClaveRegistro, "DataDir");
        if (string.IsNullOrWhiteSpace(datosDir))
          datosDir = @"C:\ServicioComunitario\datos";
      }
      datosDir = datosDir.TrimEnd('\\', '/');

      if (!Directory.Exists(appDir))
        errores.Add("No se encontró la carpeta de la aplicación: " + appDir);

      if (!File.Exists(Path.Combine(appDir, "main.py")))
        errores.Add("No se encontró main.py en la instalación: " + appDir);

      if (!File.Exists(Path.Combine(appDir, ".venv", "Scripts", "python.exe")))
        errores.Add("No se encontró el entorno virtual de la instalación: " +
          Path.Combine(appDir, ".venv", "Scripts", "python.exe"));

      if (!Directory.Exists(datosDir))
        errores.Add("No se encontró la carpeta de datos: " + datosDir);

      var envFile = Path.Combine(datosDir, ".env");
      if (!File.Exists(envFile))
        errores.Add("No se encontró el archivo de configuración: " + envFile);

      if (!File.Exists(Path.Combine(datosDir, "acceso.txt")))
        avisos.Add("No se encontró acceso.txt; el health check usará localhost.");

      var env = Utilidades.LeerEnv(envFile);
      if (env.Count == 0 && File.Exists(envFile))
        avisos.Add("El archivo .env está vacío o no se pudo interpretar.");

      return new Instalacion(installDir, appDir, datosDir, env, avisos);
    }

    public string VersionInstalada()
    {
      if (File.Exists(VersionFile))
      {
        try
        {
          var texto = File.ReadAllText(VersionFile).Trim();
          if (texto.Length > 0)
          {
            // version.json lo escribe este mismo actualizador. Para no depender
            // de un parser JSON completo, se busca la propiedad "version".
            var marca = "\"version\"";
            var indice = texto.IndexOf(marca, StringComparison.OrdinalIgnoreCase);
            if (indice >= 0)
            {
              var dosPuntos = texto.IndexOf(':', indice + marca.Length);
              if (dosPuntos >= 0)
              {
                var inicio = texto.IndexOf('"', dosPuntos + 1);
                if (inicio >= 0)
                {
                  var fin = texto.IndexOf('"', inicio + 1);
                  if (fin > inicio)
                    return texto.Substring(inicio + 1, fin - inicio - 1);
                }
              }
            }
          }
        }
        catch (IOException)
        {
          // Si no se puede leer, se asume la versión base.
        }
      }
      return "1.0.0";
    }

    public string HashImpactoBaseDatos()
    {
      return Utilidades.HashSha256Combinado(new[]
      {
        "models/db.py",
        "models/enums.py",
        "core/migraciones.py",
        "core/semilla.py"
      }, DirectorioApp);
    }

    public string HashRequirements()
    {
      return Utilidades.HashSha256(RequirementsFile);
    }

    public bool ExisteServicio()
    {
      return ServicioInstalado();
    }

    private static bool ServicioInstalado()
    {
      try
      {
        using (var servicio = new ServiceController(IdServicio))
        {
          var estado = servicio.Status;
          return true;
        }
      }
      catch (InvalidOperationException)
      {
        return false;
      }
      catch (System.ComponentModel.Win32Exception)
      {
        // Sin permisos para consultar no se puede afirmar que no exista.
        // sc.exe query devuelve un código más fiable en ese caso.
        try
        {
          var salida = Utilidades.EjecutarYLeer(
            Path.Combine(Environment.SystemDirectory, "sc.exe"),
            "query " + IdServicio, 10000);
          return salida.IndexOf("SERVICE_NAME", StringComparison.OrdinalIgnoreCase) >= 0;
        }
        catch
        {
          return false;
        }
      }
    }

    public string EstadoServicio()
    {
      try
      {
        using (var servicio = new ServiceController(IdServicio))
        {
          return servicio.Status.ToString();
        }
      }
      catch (Exception error)
      {
        return "desconocido (" + error.Message + ")";
      }
    }

    private static string LeerRegistro(string subclave, string valor)
    {
      try
      {
        using (var clave = Registry.LocalMachine.OpenSubKey(subclave))
        {
          if (clave == null) return null;
          return clave.GetValue(valor) as string;
        }
      }
      catch (Exception)
      {
        return null;
      }
    }
  }
}
