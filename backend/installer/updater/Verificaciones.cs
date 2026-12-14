using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Sockets;
using System.Text;

namespace ServicioComunitario.Actualizador
{
  public sealed class ResultadoVerificacion
  {
    public readonly List<string> Errores = new List<string>();
    public readonly List<string> Avisos = new List<string>();
    public readonly List<string> Pasos = new List<string>();
    public bool Ok { get { return Errores.Count == 0; } }
  }

  /// <summary>
  /// Comprobaciones previas. Todo lo que se pueda detectar antes de detener el
  /// servicio se detecta aquí; si hay errores, no se toca la instalación.
  /// </summary>
  public static class Verificaciones
  {
    public static ResultadoVerificacion Ejecutar(
      Instalacion instalacion,
      Manifiesto manifiesto,
      string payloadRuta)
    {
      var resultado = new ResultadoVerificacion();
      foreach (var aviso in instalacion.Avisos) resultado.Avisos.Add(aviso);

      resultado.Pasos.Add("Instalación: " + instalacion.DirectorioInstalacion);
      resultado.Pasos.Add("Aplicación:  " + instalacion.DirectorioApp);
      resultado.Pasos.Add("Datos:       " + instalacion.DirectorioDatos);

      if (instalacion.ExisteServicio())
        resultado.Pasos.Add("Servicio:    " + instalacion.EstadoServicio());
      else
        resultado.Errores.Add("No existe el servicio de Windows '" + Instalacion.IdServicio + "'.");

      VerificarVersiones(instalacion, manifiesto, resultado);
      VerificarPython(instalacion, manifiesto, resultado);
      VerificarImpactoBaseDatos(instalacion, manifiesto, resultado);
      VerificarRequirements(instalacion, manifiesto, resultado);
      VerificarEnv(instalacion, manifiesto, resultado);
      VerificarPayload(manifiesto, payloadRuta, resultado);
      VerificarPostgres(instalacion, resultado);
      VerificarEscritura(instalacion, resultado);
      VerificarTailscale(instalacion, resultado);

      return resultado;
    }

    private static void VerificarVersiones(Instalacion instalacion, Manifiesto manifiesto,
      ResultadoVerificacion resultado)
    {
      var instalada = instalacion.VersionInstalada();
      resultado.Pasos.Add("Versión instalada: " + instalada);
      resultado.Pasos.Add("Versión nueva:     " + manifiesto.Version);

      if (!string.IsNullOrWhiteSpace(manifiesto.VersionMinima) &&
          !Utilidades.VersionMayorOIgual(instalada, manifiesto.VersionMinima))
      {
        resultado.Errores.Add(
          "La versión instalada (" + instalada + ") es anterior a la mínima requerida (" +
          manifiesto.VersionMinima + "). Aplicá primero una actualización intermedia o el instalador completo.");
      }

      if (Utilidades.VersionMenor(manifiesto.Version, instalada))
      {
        resultado.Errores.Add(
          "El paquete es anterior a la versión instalada (" + manifiesto.Version +
          " < " + instalada + "). No se permite bajar de versión.");
      }
      else if (string.Equals(manifiesto.Version, instalada, StringComparison.OrdinalIgnoreCase))
      {
        resultado.Avisos.Add("La versión instalada ya es " + instalada + ".");
      }
    }

    private static void VerificarPython(Instalacion instalacion, Manifiesto manifiesto,
      ResultadoVerificacion resultado)
    {
      try
      {
        var version = Utilidades.EjecutarYLeer(
          instalacion.PythonExe,
          "-c \"import sys; print('%d.%d' % sys.version_info[:2])\"",
          15000);

        resultado.Pasos.Add("Python: " + version);
        if (!string.IsNullOrWhiteSpace(manifiesto.Python) &&
            !version.StartsWith(manifiesto.Python, StringComparison.Ordinal))
        {
          resultado.Errores.Add(
            "El paquete requiere Python " + manifiesto.Python + " y la instalación usa " +
            version + ". Esto requiere el instalador completo.");
        }
      }
      catch (Exception error)
      {
        resultado.Errores.Add("No se pudo ejecutar el Python de la instalación: " + error.Message);
      }
    }

    private static void VerificarImpactoBaseDatos(Instalacion instalacion, Manifiesto manifiesto,
      ResultadoVerificacion resultado)
    {
      try
      {
        var actual = instalacion.HashImpactoBaseDatos();
        if (string.IsNullOrWhiteSpace(manifiesto.HashImpactoBaseDatos))
        {
          resultado.Avisos.Add("El paquete no declara hash de impacto de base de datos.");
          return;
        }

        if (!string.Equals(actual, manifiesto.HashImpactoBaseDatos, StringComparison.OrdinalIgnoreCase))
        {
          resultado.Errores.Add(
            "Este paquete cambia modelos, migraciones o semilla de la base de datos. " +
            "El actualizador normal no aplica cambios de esquema; requiere un procedimiento aparte.");
        }
        else
        {
          resultado.Pasos.Add("Base de datos: sin cambios de esquema");
        }
      }
      catch (Exception error)
      {
        resultado.Errores.Add("No se pudo calcular el impacto de base de datos: " + error.Message);
      }
    }

    private static void VerificarRequirements(Instalacion instalacion, Manifiesto manifiesto,
      ResultadoVerificacion resultado)
    {
      try
      {
        var actual = instalacion.HashRequirements();
        if (string.IsNullOrWhiteSpace(manifiesto.HashRequirements))
        {
          resultado.Avisos.Add("El paquete no declara hash de requirements.txt.");
          return;
        }

        if (string.Equals(actual, manifiesto.HashRequirements, StringComparison.OrdinalIgnoreCase))
        {
          resultado.Pasos.Add("Dependencias: sin cambios");
          return;
        }

        if (!manifiesto.IncluyeWheels)
        {
          resultado.Errores.Add(
            "Cambiaron las dependencias y el paquete no incluye wheels offline. " +
            "Generá el paquete con dependencias o usá el instalador completo.");
          return;
        }

        resultado.Avisos.Add("Cambiaron las dependencias: se instalarán desde los wheels del paquete.");
      }
      catch (Exception error)
      {
        resultado.Errores.Add("No se pudo leer requirements.txt de la instalación: " + error.Message);
      }
    }

    private static void VerificarEnv(Instalacion instalacion, Manifiesto manifiesto,
      ResultadoVerificacion resultado)
    {
      var faltantes = new List<string>();
      foreach (var clave in manifiesto.EnvRequerido)
      {
        if (string.IsNullOrWhiteSpace(clave)) continue;
        if (!instalacion.Env.ContainsKey(clave) ||
            string.IsNullOrWhiteSpace(instalacion.Env[clave]))
        {
          faltantes.Add(clave);
        }
      }

      if (faltantes.Count > 0)
      {
        resultado.Errores.Add(
          "Faltan variables en el .env de producción: " + string.Join(", ", faltantes.ToArray()));
      }
      else
      {
        resultado.Pasos.Add("Configuración .env: completa");
      }
    }

    private static void VerificarPayload(Manifiesto manifiesto, string payloadRuta,
      ResultadoVerificacion resultado)
    {
      if (string.IsNullOrWhiteSpace(manifiesto.HashPayload))
      {
        resultado.Avisos.Add("El manifiesto no declara hash del payload.");
        return;
      }

      if (string.IsNullOrWhiteSpace(payloadRuta) || !File.Exists(payloadRuta))
      {
        resultado.Errores.Add("El manifiesto declara un payload, pero el ejecutable no lo contiene.");
        return;
      }

      try
      {
        var info = new FileInfo(payloadRuta);
        var hash = Utilidades.HashSha256(payloadRuta);
        if (!string.Equals(hash, manifiesto.HashPayload, StringComparison.OrdinalIgnoreCase))
        {
          resultado.Errores.Add("El payload está dañado: el SHA256 no coincide con el manifiesto.");
          return;
        }

        resultado.Pasos.Add("Payload: " + Utilidades.FormatearBytes(info.Length) + " verificado");
      }
      catch (Exception error)
      {
        resultado.Errores.Add("No se pudo verificar el payload: " + error.Message);
      }
    }

    private static void VerificarPostgres(Instalacion instalacion, ResultadoVerificacion resultado)
    {
      string host;
      string puertoTexto;
      if (!instalacion.Env.TryGetValue("POSTGRES_HOST", out host) ||
          !instalacion.Env.TryGetValue("POSTGRES_PORT", out puertoTexto))
      {
        resultado.Avisos.Add("No se pudo determinar el host/puerto de PostgreSQL desde el .env.");
        return;
      }

      int puerto;
      if (!int.TryParse(puertoTexto, out puerto) || puerto <= 0)
      {
        resultado.Errores.Add("El puerto de PostgreSQL del .env no es válido: " + puertoTexto);
        return;
      }

      if (string.IsNullOrWhiteSpace(host)) host = "127.0.0.1";
      if (!ProbarTcp(host, puerto, 3000))
      {
        resultado.Errores.Add(
          "PostgreSQL no responde en " + host + ":" + puerto +
          ". Iniciá el servicio de PostgreSQL y volvé a intentar.");
      }
      else
      {
        resultado.Pasos.Add("PostgreSQL: responde en " + host + ":" + puerto);
      }
    }

    private static bool ProbarTcp(string host, int puerto, int timeoutMs)
    {
      TcpClient cliente = null;
      try
      {
        cliente = new TcpClient();
        var tarea = cliente.BeginConnect(host, puerto, null, null);
        if (!tarea.AsyncWaitHandle.WaitOne(timeoutMs))
          return false;
        cliente.EndConnect(tarea);
        return cliente.Connected;
      }
      catch
      {
        return false;
      }
      finally
      {
        if (cliente != null) cliente.Close();
      }
    }

    private static void VerificarEscritura(Instalacion instalacion, ResultadoVerificacion resultado)
    {
      var prueba = Path.Combine(instalacion.DirectorioDatos,
        ".actualizador-prueba-" + Guid.NewGuid().ToString("N") + ".tmp");
      try
      {
        File.WriteAllText(prueba, "prueba", Encoding.UTF8);
        File.Delete(prueba);
        resultado.Pasos.Add("Carpeta de datos: escribible");
      }
      catch (Exception error)
      {
        resultado.Errores.Add("La carpeta de datos no es escribible: " + error.Message);
      }
      finally
      {
        try { if (File.Exists(prueba)) File.Delete(prueba); } catch { }
      }
    }

    private static void VerificarTailscale(Instalacion instalacion, ResultadoVerificacion resultado)
    {
      string hostname;
      if (!instalacion.Env.TryGetValue("SERVICIO_HOSTNAME", out hostname) ||
          string.IsNullOrWhiteSpace(hostname) ||
          hostname.Equals("127.0.0.1", StringComparison.OrdinalIgnoreCase) ||
          hostname.Equals("localhost", StringComparison.OrdinalIgnoreCase))
      {
        resultado.Pasos.Add("Tailscale: no requerido para este host");
        return;
      }

      var exe = BuscarTailscale();
      if (exe == null)
      {
        resultado.Avisos.Add("No se encontró tailscale.exe; no se pudo verificar la conexión.");
        return;
      }

      try
      {
        Utilidades.EjecutarYLeer(exe, "status", 10000);
        resultado.Pasos.Add("Tailscale: conectado (" + hostname + ")");
      }
      catch (Exception error)
      {
        // El servicio se publica en la IP de Tailscale. Si la red no está
        // conectada, el arranque puede fallar y el health check daría un falso
        // negativo; conviene abortar antes de detener el servicio actual.
        resultado.Errores.Add(
          "Tailscale no respondió correctamente: " + error.Message +
          ". Conectá Tailscale antes de actualizar.");
      }
    }

    private static string BuscarTailscale()
    {
      var candidatos = new[]
      {
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
          "Tailscale", "tailscale.exe"),
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
          "Tailscale", "tailscale.exe")
      };

      foreach (var candidato in candidatos)
      {
        if (File.Exists(candidato)) return candidato;
      }

      var path = Environment.GetEnvironmentVariable("PATH") ?? "";
      foreach (var carpeta in path.Split(';'))
      {
        if (string.IsNullOrWhiteSpace(carpeta)) continue;
        try
        {
          var candidato = Path.Combine(carpeta.Trim(), "tailscale.exe");
          if (File.Exists(candidato)) return candidato;
        }
        catch { }
      }
      return null;
    }
  }
}
