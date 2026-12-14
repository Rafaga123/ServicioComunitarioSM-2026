using System;
using System.Globalization;
using System.IO;
using System.Text;

namespace ServicioComunitario.Actualizador
{
  /// <summary>Registro de la actualización, visible para soporte.</summary>
  public sealed class Registro
  {
    private readonly object _candado = new object();
    private readonly string _ruta;
    private readonly Action<string> _observador;

    public string Ruta { get { return _ruta; } }

    public Registro(string datosDir, string version, Action<string> observador = null)
    {
      var logs = Path.Combine(datosDir, "logs");
      Directory.CreateDirectory(logs);
      var sello = DateTime.Now.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture);
      _ruta = Path.Combine(logs, "actualizacion-" + version + "-" + sello + ".log");
      _observador = observador;
      Escribir("INFO", "Inicio del actualizador " + version);
    }

    public void Info(string mensaje) { Escribir("INFO", mensaje); }
    public void Aviso(string mensaje) { Escribir("AVISO", mensaje); }
    public void Error(string mensaje) { Escribir("ERROR", mensaje); }

    public void Error(string mensaje, Exception error)
    {
      Escribir("ERROR", mensaje + " :: " + error.GetType().Name + ": " + error.Message);
      if (error.StackTrace != null)
        Escribir("ERROR", error.StackTrace);
    }

    private void Escribir(string nivel, string mensaje)
    {
      lock (_candado)
      {
        var linea = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture) +
          " [" + nivel + "] " + mensaje + Environment.NewLine;
        File.AppendAllText(_ruta, linea, new UTF8Encoding(false));

        if (_observador != null)
        {
          try { _observador(nivel + ": " + mensaje); } catch { }
        }
      }
    }
  }
}
