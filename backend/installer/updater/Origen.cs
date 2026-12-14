using System;
using System.IO;
using System.Reflection;

namespace ServicioComunitario.Actualizador
{
  /// <summary>
  /// Obtiene el manifiesto y el payload, ya sea de los recursos embebidos en el
  /// EXE o de rutas externas usadas durante el desarrollo.
  /// </summary>
  internal static class Origen
  {
    private const string CarpetaTemporal = "ServicioComunitarioActualizador";
    private static readonly TimeSpan AntiguedadMaxima = TimeSpan.FromDays(1);

    public static Manifiesto CargarManifiesto(string rutaExterna)
    {
      if (!string.IsNullOrWhiteSpace(rutaExterna))
        return Manifiesto.Cargar(rutaExterna);

      return Manifiesto.CargarDeRecurso("manifest.json");
    }

    public static string ExtraerPayload(string rutaExterna)
    {
      if (!string.IsNullOrWhiteSpace(rutaExterna))
      {
        if (!File.Exists(rutaExterna))
          throw new FileNotFoundException("No se encontró el payload indicado.", rutaExterna);

        return rutaExterna;
      }

      var assembly = Assembly.GetExecutingAssembly();
      using (var stream = assembly.GetManifestResourceStream("payload.zip"))
      {
        if (stream == null) return null;

        var carpeta = Path.Combine(Path.GetTempPath(), CarpetaTemporal);
        Directory.CreateDirectory(carpeta);
        LimpiarTemporalesAntiguos(carpeta);

        var ruta = Path.Combine(carpeta,
          "payload-" + Guid.NewGuid().ToString("N") + ".zip");
        using (var salida = File.Create(ruta))
        {
          stream.CopyTo(salida);
        }
        return ruta;
      }
    }

    /// <summary>
    /// Si una ejecución anterior se cerró de golpe (corte de luz, cierre desde el
    /// Administrador de tareas), el ZIP extraído queda en %TEMP%. Se elimina al
    /// día siguiente para no acumular decenas de MB.
    /// </summary>
    private static void LimpiarTemporalesAntiguos(string carpeta)
    {
      LimpiarArchivosAntiguos(carpeta, "payload-*.zip");

      // Versiones anteriores del actualizador dejaban el ZIP suelto en %TEMP%.
      LimpiarArchivosAntiguos(Path.GetTempPath(), "servicio-comunitario-payload-*.zip");
    }

    private static void LimpiarArchivosAntiguos(string carpeta, string patron)
    {
      try
      {
        foreach (var archivo in Directory.GetFiles(carpeta, patron))
        {
          try
          {
            if (DateTime.UtcNow - File.GetLastWriteTimeUtc(archivo) > AntiguedadMaxima)
              File.Delete(archivo);
          }
          catch { }
        }
      }
      catch { }
    }
  }
}
