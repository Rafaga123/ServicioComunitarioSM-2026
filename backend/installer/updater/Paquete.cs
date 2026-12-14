using System;
using System.IO;
using System.IO.Compression;

namespace ServicioComunitario.Actualizador
{
  /// <summary>
  /// Extrae el payload embebido a una carpeta temporal y valida que no intente
  /// escribir fuera de ella.
  /// </summary>
  public sealed class Paquete : IDisposable
  {
    public string DirectorioExtraido { get; private set; }
    public string DirectorioApp { get; private set; }
    public string DirectorioWheels { get; private set; }

    public bool TieneWheels
    {
      get { return Directory.Exists(DirectorioWheels); }
    }

    private Paquete(string directorioExtraido)
    {
      DirectorioExtraido = directorioExtraido;
      DirectorioApp = Path.Combine(directorioExtraido, "app");
      DirectorioWheels = Path.Combine(directorioExtraido, "wheels");
    }

    public static Paquete Extraer(string rutaZip, string baseTemporal)
    {
      if (!File.Exists(rutaZip))
        throw new FileNotFoundException("No se encontró el payload.", rutaZip);

      var destino = Path.Combine(baseTemporal, "paquete-" + Guid.NewGuid().ToString("N"));
      Directory.CreateDirectory(destino);
      var raiz = Path.GetFullPath(destino) + Path.DirectorySeparatorChar;

      try
      {
        using (var zip = ZipFile.OpenRead(rutaZip))
        {
          foreach (var entrada in zip.Entries)
          {
            if (string.IsNullOrEmpty(entrada.Name)) continue;

            var relativa = entrada.FullName.Replace('/', Path.DirectorySeparatorChar);
            var salida = Path.GetFullPath(Path.Combine(destino, relativa));
            if (!salida.StartsWith(raiz, StringComparison.OrdinalIgnoreCase))
            {
              throw new InvalidOperationException(
                "El payload contiene una ruta no válida: " + entrada.FullName);
            }

            var carpeta = Path.GetDirectoryName(salida);
            if (!string.IsNullOrEmpty(carpeta)) Directory.CreateDirectory(carpeta);
            entrada.ExtractToFile(salida, true);
          }
        }

        var paquete = new Paquete(destino);
        if (!File.Exists(Path.Combine(paquete.DirectorioApp, "main.py")))
          throw new InvalidOperationException("El payload no contiene app/main.py.");

        if (!File.Exists(Path.Combine(paquete.DirectorioApp, "requirements.txt")))
          throw new InvalidOperationException("El payload no contiene app/requirements.txt.");

        return paquete;
      }
      catch
      {
        try { Directory.Delete(destino, true); } catch { }
        throw;
      }
    }

    public void Dispose()
    {
      Limpiar();
    }

    public void Limpiar()
    {
      try
      {
        if (Directory.Exists(DirectorioExtraido))
          Directory.Delete(DirectorioExtraido, true);
      }
      catch { }
    }
  }
}
