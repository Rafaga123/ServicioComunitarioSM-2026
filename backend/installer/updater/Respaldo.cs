using System;
using System.Globalization;
using System.IO;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;

namespace ServicioComunitario.Actualizador
{
  [DataContract]
  public sealed class RespaldoInfo
  {
    [DataMember(Name = "version_anterior")] public string VersionAnterior { get; set; }
    [DataMember(Name = "version_nueva")] public string VersionNueva { get; set; }
    [DataMember(Name = "commit")] public string Commit { get; set; }
    [DataMember(Name = "creado_en")] public string CreadoEn { get; set; }
    [DataMember(Name = "app_dir")] public string AppDir { get; set; }
    [DataMember(Name = "datos_dir")] public string DatosDir { get; set; }
  }

  /// <summary>
  /// Copia de seguridad del código y de los archivos que el actualizador puede
  /// modificar. La carpeta de datos y los adjuntos no se copian.
  /// </summary>
  public sealed class Respaldo
  {
    private readonly Instalacion _instalacion;
    private readonly Registro _log;

    public string Directorio { get; private set; }
    public string RutaApp { get; private set; }
    public string RutaEnv { get; private set; }
    public string RutaVersion { get; private set; }

    private Respaldo(Instalacion instalacion, Registro log, string directorio)
    {
      _instalacion = instalacion;
      _log = log;
      Directorio = directorio;
      RutaApp = Path.Combine(directorio, "app");
      RutaEnv = Path.Combine(directorio, ".env");
      RutaVersion = Path.Combine(directorio, "version.json");
    }

    public static Respaldo Crear(Instalacion instalacion, Manifiesto manifiesto,
      Registro log, string versionInstalada)
    {
      var backups = Path.Combine(instalacion.DirectorioDatos, "backups");
      Directory.CreateDirectory(backups);

      var sello = DateTime.Now.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture);
      var directorio = Path.Combine(backups, "update-" + manifiesto.Version + "-" + sello);
      var intento = 1;
      while (Directory.Exists(directorio))
      {
        directorio = Path.Combine(backups,
          "update-" + manifiesto.Version + "-" + sello + "-" + intento);
        intento++;
      }

      var respaldo = new Respaldo(instalacion, log, directorio);
      Directory.CreateDirectory(directorio);

      log.Info("Creando respaldo en " + directorio);
      Utilidades.CopiarDirectorio(
        instalacion.DirectorioApp,
        respaldo.RutaApp,
        new[] { ".venv", ".venv-nuevo", ".venv-anterior", "__pycache__", ".pytest_cache" },
        new[] { ".pyc", ".pyo" });

      if (File.Exists(instalacion.EnvFile))
        File.Copy(instalacion.EnvFile, respaldo.RutaEnv, true);

      if (File.Exists(instalacion.VersionFile))
        File.Copy(instalacion.VersionFile, respaldo.RutaVersion, true);

      var info = new RespaldoInfo
      {
        VersionAnterior = versionInstalada,
        VersionNueva = manifiesto.Version,
        Commit = manifiesto.Commit,
        CreadoEn = DateTime.Now.ToString("o", CultureInfo.InvariantCulture),
        AppDir = instalacion.DirectorioApp,
        DatosDir = instalacion.DirectorioDatos
      };

      using (var stream = File.Create(Path.Combine(directorio, "respaldo.json")))
      {
        new DataContractJsonSerializer(typeof(RespaldoInfo)).WriteObject(stream, info);
      }

      log.Info("Respaldo creado.");
      return respaldo;
    }

    public void Restaurar()
    {
      _log.Info("Restaurando respaldo " + Directorio);

      if (!Directory.Exists(RutaApp))
        throw new DirectoryNotFoundException("El respaldo no contiene la carpeta app.");

      Utilidades.LimpiarDirectorio(_instalacion.DirectorioApp,
        new[] { ".venv", "servicio-comunitario.xml" });
      Utilidades.CopiarDirectorio(
        RutaApp,
        _instalacion.DirectorioApp,
        new string[0],
        new string[0]);

      if (File.Exists(RutaEnv))
        File.Copy(RutaEnv, _instalacion.EnvFile, true);

      if (File.Exists(RutaVersion))
        File.Copy(RutaVersion, _instalacion.VersionFile, true);
      else if (File.Exists(_instalacion.VersionFile))
        File.Delete(_instalacion.VersionFile);

      _log.Info("Respaldo restaurado.");
    }
  }
}
