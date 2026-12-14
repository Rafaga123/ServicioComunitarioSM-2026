using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;

namespace ServicioComunitario.Actualizador
{
  /// <summary>Funciones compartidas por el núcleo del actualizador.</summary>
  internal static class Utilidades
  {
    public static string HashSha256(string ruta)
    {
      using (var sha = SHA256.Create())
      using (var stream = File.OpenRead(ruta))
      {
        return ABytesHex(sha.ComputeHash(stream));
      }
    }

    /// <summary>
    /// Hash estable de varios archivos: ruta relativa normalizada + salto de
    /// línea + contenido. El build usa exactamente el mismo cálculo.
    /// </summary>
    public static string HashSha256Combinado(IEnumerable<string> rutas, string baseDir)
    {
      using (var sha = SHA256.Create())
      using (var combinado = new MemoryStream())
      {
        foreach (var relativa in rutas)
        {
          var ruta = Path.Combine(baseDir, relativa.Replace('/', Path.DirectorySeparatorChar));
          var nombre = Encoding.UTF8.GetBytes(relativa.Replace('\\', '/') + "\n");
          combinado.Write(nombre, 0, nombre.Length);

          var contenido = File.ReadAllBytes(ruta);
          combinado.Write(contenido, 0, contenido.Length);
        }

        combinado.Position = 0;
        return ABytesHex(sha.ComputeHash(combinado));
      }
    }

    public static string ABytesHex(byte[] bytes)
    {
      var texto = new StringBuilder(bytes.Length * 2);
      foreach (var valor in bytes)
      {
        texto.Append(valor.ToString("x2", CultureInfo.InvariantCulture));
      }
      return texto.ToString();
    }

    /// <summary>Lee un .env sin interpretar comillas más allá de quitarlas.</summary>
    public static Dictionary<string, string> LeerEnv(string ruta)
    {
      var valores = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
      if (!File.Exists(ruta)) return valores;

      foreach (var linea in File.ReadAllLines(ruta, Encoding.UTF8))
      {
        var texto = linea.Trim();
        if (texto.Length == 0 || texto.StartsWith("#", StringComparison.Ordinal)) continue;

        var separador = texto.IndexOf('=');
        if (separador <= 0) continue;

        var clave = texto.Substring(0, separador).Trim();
        var valor = texto.Substring(separador + 1).Trim();
        if (valor.Length >= 2 && valor[0] == '"' && valor[valor.Length - 1] == '"')
        {
          valor = valor.Substring(1, valor.Length - 2).Replace("\\\"", "\"");
        }
        valores[clave] = valor;
      }
      return valores;
    }

    public static bool VersionMayorOIgual(string actual, string minima)
    {
      Version vActual;
      Version vMinima;
      if (!Version.TryParse(actual, out vActual) || !Version.TryParse(minima, out vMinima))
      {
        return false;
      }
      return vActual >= vMinima;
    }

    public static bool VersionMenor(string actual, string otra)
    {
      Version vActual;
      Version vOtra;
      if (!Version.TryParse(actual, out vActual) || !Version.TryParse(otra, out vOtra))
      {
        return false;
      }
      return vActual < vOtra;
    }

    public static string FormatearBytes(long bytes)
    {
      if (bytes >= 1024L * 1024L * 1024L)
        return string.Format(CultureInfo.InvariantCulture, "{0:0.0} GB", bytes / (1024.0 * 1024.0 * 1024.0));
      if (bytes >= 1024L * 1024L)
        return string.Format(CultureInfo.InvariantCulture, "{0:0.0} MB", bytes / (1024.0 * 1024.0));
      if (bytes >= 1024L)
        return string.Format(CultureInfo.InvariantCulture, "{0:0.0} KB", bytes / 1024.0);
      return bytes + " B";
    }

    public static string EjecutarYLeer(string ejecutable, string argumentos, int timeoutMs)
    {
      var inicio = new System.Diagnostics.ProcessStartInfo
      {
        FileName = ejecutable,
        Arguments = argumentos,
        UseShellExecute = false,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        CreateNoWindow = true
      };

      using (var proceso = System.Diagnostics.Process.Start(inicio))
      {
        var salida = proceso.StandardOutput.ReadToEnd();
        var error = proceso.StandardError.ReadToEnd();
        if (!proceso.WaitForExit(timeoutMs))
        {
          try { proceso.Kill(); } catch { }
          throw new TimeoutException("El comando tardó demasiado: " + ejecutable);
        }
        if (proceso.ExitCode != 0)
        {
          throw new InvalidOperationException(
            "El comando falló (" + proceso.ExitCode + "): " + ejecutable + " " + argumentos +
            Environment.NewLine + salida + Environment.NewLine + error);
        }
        return salida.Trim();
      }
    }
  }
}
