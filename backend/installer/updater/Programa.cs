using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;

namespace ServicioComunitario.Actualizador
{
  /// <summary>
  /// Núcleo de consola del actualizador. En esta primera etapa solo detecta la
  /// instalación y simula las comprobaciones; no reemplaza archivos.
  /// </summary>
  internal static class Programa
  {
    private static string _appDir;
    private static string _datosDir;
    private static string _manifestRuta;
    private static string _payloadRuta;
    private static bool _aplicar;
    private static bool _ayuda;
    private static bool _soloVersion;

    private static int Main(string[] args)
    {
      try { Console.OutputEncoding = Encoding.UTF8; } catch { }

      if (!LeerArgumentos(args))
      {
        MostrarAyuda();
        return 2;
      }

      if (_ayuda)
      {
        MostrarAyuda();
        return 0;
      }

      try
      {
        var manifiesto = CargarManifiesto();
        manifiesto.Validar();

        if (_soloVersion)
        {
          Console.WriteLine(manifiesto.Version);
          return 0;
        }

        Console.WriteLine("Servicio Comunitario SM - Actualizador");
        Console.WriteLine("Versión del paquete: " + manifiesto.Version);
        if (!string.IsNullOrWhiteSpace(manifiesto.Commit))
          Console.WriteLine("Commit: " + manifiesto.Commit);
        if (!string.IsNullOrWhiteSpace(manifiesto.Fecha))
          Console.WriteLine("Fecha:  " + manifiesto.Fecha);
        Console.WriteLine();

        var payloadTemporal = ExtraerPayloadSiHaceFalta();
        try
        {
          List<string> erroresDeteccion;
          var instalacion = Instalacion.Detectar(_appDir, _datosDir, out erroresDeteccion);
          if (erroresDeteccion.Count > 0)
          {
            Console.WriteLine("DETECCIÓN DE LA INSTALACIÓN");
            foreach (var error in erroresDeteccion) Console.WriteLine("  ERROR: " + error);
            Console.WriteLine();
            Console.WriteLine("No se puede continuar.");
            return 1;
          }

          var resultado = Verificaciones.Ejecutar(instalacion, manifiesto, payloadTemporal);
          ImprimirResultado(resultado);

          if (!resultado.Ok)
          {
            Console.WriteLine();
            Console.WriteLine("NO SE PUEDE ACTUALIZAR. Corregí los errores anteriores.");
            return 1;
          }

          if (!_aplicar)
          {
            Console.WriteLine();
            Console.WriteLine("SIMULACIÓN CORRECTA: la instalación está lista para actualizar.");
            return 0;
          }

          if (string.IsNullOrWhiteSpace(payloadTemporal) || !File.Exists(payloadTemporal))
          {
            Console.WriteLine();
            Console.WriteLine("ERROR: no hay payload para aplicar.");
            return 1;
          }

          Console.WriteLine();
          Console.WriteLine("Aplicando actualización...");
          var registro = new Registro(instalacion.DirectorioDatos, manifiesto.Version);
          var aplicador = new Aplicador(instalacion, manifiesto, payloadTemporal, registro);
          try
          {
            aplicador.Aplicar();
            return 0;
          }
          catch (ActualizacionFallidaException error)
          {
            Console.WriteLine();
            Console.WriteLine(error.Message);
            Console.WriteLine("Registro: " + registro.Ruta);
            return 1;
          }
        }
        finally
        {
          if (payloadTemporal != null)
          {
            try { File.Delete(payloadTemporal); } catch { }
          }
        }
      }
      catch (Exception error)
      {
        Console.WriteLine();
        Console.WriteLine("ERROR: " + error.Message);
        return 2;
      }
    }

    private static bool LeerArgumentos(string[] args)
    {
      for (var i = 0; i < args.Length; i++)
      {
        var arg = args[i];
        switch (arg.ToLowerInvariant())
        {
          case "--ayuda":
          case "-h":
          case "/?":
            _ayuda = true;
            break;
          case "--version":
            _soloVersion = true;
            break;
          case "--simular":
            _aplicar = false;
            break;
          case "--aplicar":
            _aplicar = true;
            break;
          case "--app-dir":
            if (++i >= args.Length) return false;
            _appDir = args[i];
            break;
          case "--datos-dir":
            if (++i >= args.Length) return false;
            _datosDir = args[i];
            break;
          case "--manifest":
            if (++i >= args.Length) return false;
            _manifestRuta = args[i];
            break;
          case "--payload":
            if (++i >= args.Length) return false;
            _payloadRuta = args[i];
            break;
          default:
            Console.WriteLine("Argumento desconocido: " + arg);
            return false;
        }
      }
      return true;
    }

    private static Manifiesto CargarManifiesto()
    {
      if (!string.IsNullOrWhiteSpace(_manifestRuta))
        return Manifiesto.Cargar(_manifestRuta);

      return Manifiesto.CargarDeRecurso("manifest.json");
    }

    private static string ExtraerPayloadSiHaceFalta()
    {
      if (!string.IsNullOrWhiteSpace(_payloadRuta))
        return _payloadRuta;

      var assembly = Assembly.GetExecutingAssembly();
      using (var stream = assembly.GetManifestResourceStream("payload.zip"))
      {
        if (stream == null) return null;

        var ruta = Path.Combine(Path.GetTempPath(),
          "servicio-comunitario-payload-" + Guid.NewGuid().ToString("N") + ".zip");
        using (var salida = File.Create(ruta))
        {
          stream.CopyTo(salida);
        }
        return ruta;
      }
    }

    private static void ImprimirResultado(ResultadoVerificacion resultado)
    {
      Console.WriteLine("COMPROBACIONES PREVIAS");
      foreach (var paso in resultado.Pasos)
        Console.WriteLine("  OK:    " + paso);

      if (resultado.Avisos.Count > 0)
      {
        Console.WriteLine();
        Console.WriteLine("AVISOS");
        foreach (var aviso in resultado.Avisos)
          Console.WriteLine("  AVISO: " + aviso);
      }

      if (resultado.Errores.Count > 0)
      {
        Console.WriteLine();
        Console.WriteLine("ERRORES");
        foreach (var error in resultado.Errores)
          Console.WriteLine("  ERROR: " + error);
      }
    }

    private static void MostrarAyuda()
    {
      Console.WriteLine("Servicio Comunitario SM - Actualizador (núcleo de pruebas)");
      Console.WriteLine();
      Console.WriteLine("Uso:");
      Console.WriteLine("  Actualizador --simular [opciones]");
      Console.WriteLine("  Actualizador --aplicar [opciones]");
      Console.WriteLine("  Actualizador --version");
      Console.WriteLine();
      Console.WriteLine("Opciones:");
      Console.WriteLine("  --simular             Detecta y verifica sin modificar nada (por defecto).");
      Console.WriteLine("  --aplicar             Respalda, reemplaza, verifica y hace rollback si falla.");
      Console.WriteLine("  --app-dir <ruta>      Fuerza la carpeta de la aplicación ({app}\\app).");
      Console.WriteLine("  --datos-dir <ruta>    Fuerza la carpeta de datos.");
      Console.WriteLine("  --manifest <ruta>     Usa un manifiesto externo (desarrollo).");
      Console.WriteLine("  --payload <ruta>      Usa un payload externo (desarrollo).");
      Console.WriteLine("  --version             Muestra la versión del paquete.");
      Console.WriteLine("  --ayuda               Muestra esta ayuda.");
    }
  }
}
