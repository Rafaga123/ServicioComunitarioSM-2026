// Icono de bandeja del Servicio Comunitario SM.
// Se compila durante build_release.ps1 con el csc de .NET Framework incluido
// en Windows, para que el proceso aparezca con nombre propio en el
// Administrador de tareas y no como un powershell.exe genérico.

using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.ServiceProcess;
using System.Windows.Forms;

internal sealed class Bandeja : ApplicationContext
{
  private const string NombreServicio = "servicio-comunitario-sm";
  private readonly NotifyIcon _icono;
  private readonly string _datosDir;

  [STAThread]
  private static void Main(string[] args)
  {
    string datos = args.Length > 0 ? args[0] : @"C:\ServicioComunitario\datos";
    Application.Run(new Bandeja(datos));
  }

  private Bandeja(string datosDir)
  {
    _datosDir = datosDir;

    _icono = new NotifyIcon
    {
      Text = "Servicio Comunitario SM",
      Visible = true
    };

    string rutaIcono = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "app", "assets", "logo_santa_marta_grande.png");
    if (File.Exists(rutaIcono))
    {
      using (var mapa = new Bitmap(rutaIcono))
      {
        _icono.Icon = Icon.FromHandle(mapa.GetHicon());
      }
    }
    else
    {
      _icono.Icon = SystemIcons.Application;
    }

    var menu = new ContextMenuStrip();
    menu.Items.Add("Abrir sistema", null, (sender, args) => Abrir());
    menu.Items.Add(new ToolStripSeparator());
    menu.Items.Add("Detener servicio", null, (sender, args) => Controlar(false));
    menu.Items.Add("Iniciar servicio", null, (sender, args) => Controlar(true));
    menu.Items.Add(new ToolStripSeparator());
    menu.Items.Add("Salir", null, (sender, args) => Salir());
    _icono.ContextMenuStrip = menu;
  }

  private void Abrir()
  {
    try
    {
      string ruta = Path.Combine(_datosDir, "acceso.txt");
      if (!File.Exists(ruta))
      {
        Aviso("No se encontró acceso.txt.", ToolTipIcon.Error);
        return;
      }

      string url = File.ReadAllLines(ruta)[0].Trim();
      if (!string.IsNullOrEmpty(url))
      {
        Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
      }
    }
    catch (Exception error)
    {
      Aviso(error.Message, ToolTipIcon.Error);
    }
  }

  private void Controlar(bool iniciar)
  {
    try
    {
      using (var servicio = new ServiceController(NombreServicio))
      {
        if (iniciar)
        {
          if (servicio.Status != ServiceControllerStatus.Running) servicio.Start();
          servicio.WaitForStatus(ServiceControllerStatus.Running, TimeSpan.FromSeconds(15));
        }
        else
        {
          if (servicio.Status != ServiceControllerStatus.Stopped) servicio.Stop();
          servicio.WaitForStatus(ServiceControllerStatus.Stopped, TimeSpan.FromSeconds(15));
        }
      }

      Aviso(iniciar ? "Servicio iniciado." : "Servicio detenido.", ToolTipIcon.Info);
    }
    catch (Exception error)
    {
      Aviso("No se pudo cambiar el estado: " + error.Message, ToolTipIcon.Error);
    }
  }

  private void Salir()
  {
    Controlar(false);
    _icono.Visible = false;
    _icono.Dispose();
    ExitThread();
  }

  private void Aviso(string texto, ToolTipIcon tipo)
  {
    _icono.ShowBalloonTip(2500, "Servicio Comunitario", texto, tipo);
  }
}
