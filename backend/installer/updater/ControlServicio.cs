using System;
using System.ServiceProcess;

namespace ServicioComunitario.Actualizador
{
  /// <summary>
  /// Acceso al servicio de Windows. Se separa en una interfaz para poder
  /// probar el flujo de actualización sin instalar un servicio real.
  /// </summary>
  public interface IControlServicio
  {
    bool Existe();
    string Estado();
    bool EnEjecucion();
    void Detener(TimeSpan timeout);
    void Iniciar(TimeSpan timeout);
  }

  public sealed class ControlServicioWindows : IControlServicio
  {
    public static bool Instalado()
    {
      try
      {
        using (var servicio = new ServiceController(Instalacion.IdServicio))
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
        // Sin permisos para consultar el servicio se usa sc.exe, que da un
        // código más fiable que una excepción de acceso.
        try
        {
          var salida = Utilidades.EjecutarYLeer(
            System.IO.Path.Combine(Environment.SystemDirectory, "sc.exe"),
            "query " + Instalacion.IdServicio, 10000);
          return salida.IndexOf("SERVICE_NAME", StringComparison.OrdinalIgnoreCase) >= 0;
        }
        catch
        {
          return false;
        }
      }
    }

    public bool Existe() { return Instalado(); }

    public string Estado()
    {
      try
      {
        using (var servicio = new ServiceController(Instalacion.IdServicio))
        {
          return servicio.Status.ToString();
        }
      }
      catch (Exception error)
      {
        return "desconocido (" + error.Message + ")";
      }
    }

    public bool EnEjecucion()
    {
      try
      {
        using (var servicio = new ServiceController(Instalacion.IdServicio))
        {
          return servicio.Status != ServiceControllerStatus.Stopped &&
                 servicio.Status != ServiceControllerStatus.StopPending;
        }
      }
      catch
      {
        return false;
      }
    }

    public void Detener(TimeSpan timeout)
    {
      using (var servicio = new ServiceController(Instalacion.IdServicio))
      {
        if (servicio.Status == ServiceControllerStatus.Stopped) return;

        if (servicio.Status != ServiceControllerStatus.StopPending)
          servicio.Stop();

        servicio.WaitForStatus(ServiceControllerStatus.Stopped, timeout);
      }
    }

    public void Iniciar(TimeSpan timeout)
    {
      using (var servicio = new ServiceController(Instalacion.IdServicio))
      {
        if (servicio.Status != ServiceControllerStatus.Running)
          servicio.Start();

        servicio.WaitForStatus(ServiceControllerStatus.Running, timeout);
      }
    }
  }
}
