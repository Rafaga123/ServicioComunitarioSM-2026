using System;
using System.Globalization;
using System.IO;
using System.Security.Principal;
using System.Text;

namespace ServicioComunitario.Actualizador
{
  public sealed class ActualizacionFallidaException : Exception
  {
    public ActualizacionFallidaException(string mensaje, Exception interna)
      : base(mensaje, interna) { }
  }

  /// <summary>
  /// Aplica el paquete sobre una instalación existente. Nunca toca la base de
  /// datos, el administrador ni los archivos adjuntos.
  /// </summary>
  public sealed class Aplicador
  {
    private const string NombreMarcador = "actualizacion-en-progreso.json";

    private readonly Instalacion _instalacion;
    private readonly Manifiesto _manifiesto;
    private readonly string _payload;
    private readonly Registro _log;
    private readonly IControlServicio _servicio;
    private readonly IVerificadorSalud _salud;
    private readonly bool _omitirComprobacionAdministrador;

    private string VenvActual { get { return Path.Combine(_instalacion.DirectorioApp, ".venv"); } }
    private string VenvNuevo { get { return Path.Combine(_instalacion.DirectorioApp, ".venv-nuevo"); } }
    private string VenvAnterior { get { return Path.Combine(_instalacion.DirectorioApp, ".venv-anterior"); } }
    private string Marcador { get { return Path.Combine(_instalacion.DirectorioDatos, NombreMarcador); } }

    public Aplicador(Instalacion instalacion, Manifiesto manifiesto, string payload, Registro log,
      IControlServicio servicio = null, IVerificadorSalud salud = null,
      bool omitirComprobacionAdministrador = false)
    {
      _instalacion = instalacion;
      _manifiesto = manifiesto;
      _payload = payload;
      _log = log;
      _servicio = servicio ?? new ControlServicioWindows();
      _salud = salud ?? new VerificadorSaludHttp();
      _omitirComprobacionAdministrador = omitirComprobacionAdministrador;
    }

    public string RutaRegistro { get { return _log.Ruta; } }

    public void Aplicar()
    {
      VerificarAdministrador();
      VerificarEstadoLimpio();
      VerificarPayload();

      var versionInstalada = _instalacion.VersionInstalada();
      _log.Info("Instalación detectada en " + _instalacion.DirectorioApp);
      _log.Info("Versión instalada: " + versionInstalada + "; versión nueva: " + _manifiesto.Version);

      var respaldo = Respaldo.Crear(_instalacion, _manifiesto, _log, versionInstalada);
      EscribirMarcador(respaldo, versionInstalada);

      Paquete paquete = null;
      var venvIntercambiado = false;
      var servicioDetenido = false;
      var appReemplazada = false;
      var requiereDependencias = RequiereDependencias();

      try
      {
        paquete = Paquete.Extraer(_payload, Path.GetTempPath());

        DetenerServicio();
        servicioDetenido = true;
        ReemplazarAplicacion(paquete.DirectorioApp);
        appReemplazada = true;

        if (requiereDependencias)
        {
          CrearVenvNuevo(paquete);
          IntercambiarVenv();
          venvIntercambiado = true;
        }

        IniciarServicio();
        EsperarHealth();
        EscribirVersion();
        EliminarVenvAnterior();
        EliminarMarcador();

        _log.Info("Actualización completada correctamente.");
        Console.WriteLine("Actualización completada. Versión instalada: " + _manifiesto.Version);
      }
      catch (Exception error)
      {
        _log.Error("Falló la actualización.", error);
        var restaurado = IntentarRollback(respaldo, venvIntercambiado, servicioDetenido, appReemplazada);
        if (restaurado)
        {
          throw new ActualizacionFallidaException(
            "No se pudo actualizar. Se restauró automáticamente la versión anterior." +
            Environment.NewLine + "Registro: " + _log.Ruta, error);
        }

        throw new ActualizacionFallidaException(
          "No se pudo actualizar y tampoco se pudo restaurar automáticamente." + Environment.NewLine +
          "El sistema puede quedar detenido. Revisá el registro: " + _log.Ruta, error);
      }
      finally
      {
        if (paquete != null) paquete.Dispose();
      }
    }

    private void VerificarPayload()
    {
      if (string.IsNullOrWhiteSpace(_manifiesto.HashPayload)) return;
      if (!File.Exists(_payload))
        throw new FileNotFoundException("No se encontró el payload.", _payload);

      var hash = Utilidades.HashSha256(_payload);
      if (!string.Equals(hash, _manifiesto.HashPayload, StringComparison.OrdinalIgnoreCase))
        throw new InvalidOperationException("El payload está dañado: el SHA256 no coincide con el manifiesto.");
    }

    private void VerificarAdministrador()
    {
      if (_omitirComprobacionAdministrador) return;

      var principal = new WindowsPrincipal(WindowsIdentity.GetCurrent());
      if (!principal.IsInRole(WindowsBuiltInRole.Administrator))
      {
        throw new UnauthorizedAccessException(
          "El actualizador debe ejecutarse como Administrador.");
      }
    }

    private void VerificarEstadoLimpio()
    {
      if (File.Exists(Marcador))
      {
        throw new InvalidOperationException(
          "Hay una actualización pendiente o interrumpida. No se inicia otra hasta resolverla." +
          Environment.NewLine + "Marcador: " + Marcador);
      }

      if (Directory.Exists(VenvNuevo))
        throw new InvalidOperationException("Existe un entorno virtual temporal de una actualización anterior: " + VenvNuevo);

      if (Directory.Exists(VenvAnterior))
        throw new InvalidOperationException("Existe un entorno virtual anterior de una actualización previa: " + VenvAnterior);

      if (!Directory.Exists(VenvActual))
        throw new DirectoryNotFoundException("No se encontró el entorno virtual actual: " + VenvActual);
    }

    private bool RequiereDependencias()
    {
      if (string.IsNullOrWhiteSpace(_manifiesto.HashRequirements)) return false;
      return !string.Equals(_instalacion.HashRequirements(), _manifiesto.HashRequirements,
        StringComparison.OrdinalIgnoreCase);
    }

    private void ReemplazarAplicacion(string appNueva)
    {
      _log.Info("Reemplazando código y SPA...");
      // .venv y el XML generado del servicio son propios de esta instalación:
      // se conservan intactos. El XML de la plantilla sí viene en el payload.
      Utilidades.LimpiarDirectorio(_instalacion.DirectorioApp,
        new[] { ".venv", "servicio-comunitario.xml" });
      Utilidades.CopiarDirectorio(appNueva, _instalacion.DirectorioApp, new string[0], new string[0]);

      if (!File.Exists(Path.Combine(_instalacion.DirectorioApp, "main.py")))
        throw new InvalidOperationException("La aplicación nueva no contiene main.py.");

      if (!Directory.Exists(VenvActual))
        throw new DirectoryNotFoundException("Se perdió el entorno virtual durante el reemplazo.");
    }

    private void CrearVenvNuevo(Paquete paquete)
    {
      if (!paquete.TieneWheels)
      {
        throw new InvalidOperationException(
          "Cambiaron las dependencias, pero el payload no incluye la carpeta wheels.");
      }

      var pythonBase = Path.Combine(_instalacion.DirectorioInstalacion, "python", "python.exe");
      if (!File.Exists(pythonBase))
      {
        throw new FileNotFoundException(
          "No se encontró el Python privado de la instalación. Este cambio requiere el instalador completo.",
          pythonBase);
      }

      if (Directory.Exists(VenvNuevo))
        Directory.Delete(VenvNuevo, true);

      try
      {
        _log.Info("Creando entorno virtual nuevo...");
        Utilidades.EjecutarYLeer(pythonBase, "-m venv \"" + VenvNuevo + "\"", 300000);

        var pip = Path.Combine(VenvNuevo, "Scripts", "python.exe");
        if (!File.Exists(pip))
          throw new FileNotFoundException("El entorno virtual nuevo no tiene python.exe.", pip);

        _log.Info("Instalando dependencias desde wheels offline...");
        Utilidades.EjecutarYLeer(
          pip,
          "-m pip install --no-index --no-deps --find-links \"" + paquete.DirectorioWheels +
          "\" -r \"" + _instalacion.RequirementsFile + "\"",
          900000);
        _log.Info("Dependencias instaladas.");
      }
      catch
      {
        try { if (Directory.Exists(VenvNuevo)) Directory.Delete(VenvNuevo, true); } catch { }
        throw;
      }
    }

    private void IntercambiarVenv()
    {
      _log.Info("Intercambiando entorno virtual...");
      Directory.Move(VenvActual, VenvAnterior);
      try
      {
        Directory.Move(VenvNuevo, VenvActual);
      }
      catch
      {
        try { Directory.Move(VenvAnterior, VenvActual); } catch { }
        throw;
      }
    }

    private void RestaurarVenv()
    {
      if (!Directory.Exists(VenvAnterior)) return;

      _log.Info("Restaurando entorno virtual anterior...");
      if (Directory.Exists(VenvActual))
        Directory.Delete(VenvActual, true);

      Directory.Move(VenvAnterior, VenvActual);
    }

    private void EliminarVenvAnterior()
    {
      if (Directory.Exists(VenvAnterior))
        Directory.Delete(VenvAnterior, true);
    }

    private void DetenerServicio()
    {
      _log.Info("Deteniendo el servicio...");
      _servicio.Detener(TimeSpan.FromSeconds(90));
      _log.Info("Servicio detenido.");
    }

    private void IniciarServicio()
    {
      _log.Info("Iniciando el servicio...");
      _servicio.Iniciar(TimeSpan.FromSeconds(120));
      _log.Info("Servicio iniciado.");
    }

    private bool ServicioEnEjecucion()
    {
      return _servicio.EnEjecucion();
    }

    private void EsperarHealth()
    {
      var url = ObtenerUrlHealth();
      _log.Info("Verificando salud en " + url);
      _salud.Esperar(url);
      _log.Info("Health check correcto.");
    }

    private string ObtenerUrlHealth()
    {
      string baseUrl = null;
      if (File.Exists(_instalacion.AccesoFile))
      {
        foreach (var linea in File.ReadAllLines(_instalacion.AccesoFile))
        {
          if (!string.IsNullOrWhiteSpace(linea))
          {
            baseUrl = linea.Trim();
            break;
          }
        }
      }

      if (string.IsNullOrWhiteSpace(baseUrl))
      {
        string puerto;
        if (!_instalacion.Env.TryGetValue("SERVICIO_PORT", out puerto) ||
            string.IsNullOrWhiteSpace(puerto))
        {
          puerto = "8000";
        }
        baseUrl = "http://127.0.0.1:" + puerto;
      }

      if (!baseUrl.StartsWith("http://", StringComparison.OrdinalIgnoreCase) &&
          !baseUrl.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
      {
        baseUrl = "http://" + baseUrl;
      }

      var health = string.IsNullOrWhiteSpace(_manifiesto.Health) ? "/health" : _manifiesto.Health;
      return baseUrl.TrimEnd('/') + "/" + health.TrimStart('/');
    }

    private void EscribirVersion()
    {
      var texto = new StringBuilder();
      texto.AppendLine("{");
      texto.AppendLine("  \"version\": " + Utilidades.JsonQuote(_manifiesto.Version) + ",");
      texto.AppendLine("  \"commit\": " + Utilidades.JsonQuote(_manifiesto.Commit) + ",");
      texto.AppendLine("  \"fecha\": " + Utilidades.JsonQuote(_manifiesto.Fecha) + ",");
      texto.AppendLine("  \"instalado_en\": " + Utilidades.JsonQuote(DateTime.Now.ToString("o", CultureInfo.InvariantCulture)) + ",");
      texto.AppendLine("  \"app_dir\": " + Utilidades.JsonQuote(_instalacion.DirectorioApp) + ",");
      texto.AppendLine("  \"datos_dir\": " + Utilidades.JsonQuote(_instalacion.DirectorioDatos) + ",");
      texto.AppendLine("  \"origen\": \"actualizador\"");
      texto.AppendLine("}");
      File.WriteAllText(_instalacion.VersionFile, texto.ToString(), new UTF8Encoding(false));
      _log.Info("version.json actualizado a " + _manifiesto.Version);
    }

    private void EscribirMarcador(Respaldo respaldo, string versionAnterior)
    {
      var texto = new StringBuilder();
      texto.AppendLine("{");
      texto.AppendLine("  \"version\": " + Utilidades.JsonQuote(_manifiesto.Version) + ",");
      texto.AppendLine("  \"version_anterior\": " + Utilidades.JsonQuote(versionAnterior) + ",");
      texto.AppendLine("  \"respaldo\": " + Utilidades.JsonQuote(respaldo.Directorio) + ",");
      texto.AppendLine("  \"iniciado_en\": " + Utilidades.JsonQuote(DateTime.Now.ToString("o", CultureInfo.InvariantCulture)) + ",");
      texto.AppendLine("  \"app_dir\": " + Utilidades.JsonQuote(_instalacion.DirectorioApp) + ",");
      texto.AppendLine("  \"datos_dir\": " + Utilidades.JsonQuote(_instalacion.DirectorioDatos));
      texto.AppendLine("}");
      File.WriteAllText(Marcador, texto.ToString(), new UTF8Encoding(false));
    }

    private void EliminarMarcador()
    {
      if (File.Exists(Marcador)) File.Delete(Marcador);
    }

    private bool IntentarRollback(Respaldo respaldo, bool venvIntercambiado,
      bool servicioDetenido, bool appReemplazada)
    {
      try
      {
        _log.Info("Iniciando rollback...");

        var hayCambios = servicioDetenido || venvIntercambiado || appReemplazada;
        if (!hayCambios)
        {
          EliminarMarcador();
          _log.Info("No se modificó la instalación; no hizo falta restaurar.");
          return true;
        }

        if (ServicioEnEjecucion()) DetenerServicio();

        if (venvIntercambiado) RestaurarVenv();
        if (appReemplazada) respaldo.Restaurar();

        IniciarServicio();
        EsperarHealth();
        EliminarMarcador();
        _log.Info("Rollback completado.");
        return true;
      }
      catch (Exception error)
      {
        _log.Error("El rollback falló.", error);
        try { if (ServicioEnEjecucion()) DetenerServicio(); } catch { }
        return false;
      }
    }
  }
}
