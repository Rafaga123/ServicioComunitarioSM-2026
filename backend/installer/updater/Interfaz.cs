using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace ServicioComunitario.Actualizador
{
  internal static class InterfazPrograma
  {
    [STAThread]
    private static int Main(string[] args)
    {
      Application.EnableVisualStyles();
      Application.SetCompatibleTextRenderingDefault(false);

      Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
      Application.ThreadException += (emisor, evento) =>
      {
        MessageBox.Show(evento.Exception.Message, "Error inesperado",
          MessageBoxButtons.OK, MessageBoxIcon.Error);
      };

      Application.Run(new VentanaActualizador(args));
      return 0;
    }
  }

  internal sealed class VentanaActualizador : Form
  {
    private enum Estado { Inicial, Comprobando, Listo, Error, Aplicando, Completado }

    private string _appDirForzado;
    private string _datosDirForzado;
    private string _manifestRuta;
    private string _payloadRuta;

    private string _payloadActual;
    private string _payloadTemporal;
    private string _logRuta;
    private Manifiesto _manifiesto;
    private Instalacion _instalacion;
    private ResultadoVerificacion _verificacion;
    private Estado _estado = Estado.Inicial;
    private bool _trabajando;

    private readonly Label _lblVersionInstalada;
    private readonly Label _lblVersionNueva;
    private readonly Label _lblEstado;
    private readonly ProgressBar _progreso;
    private readonly TextBox _txtRegistro;
    private readonly Button _btnActualizar;
    private readonly Button _btnRegistro;
    private readonly Button _btnCerrar;

    public VentanaActualizador(string[] args)
    {
      LeerArgumentos(args);

      Text = "Actualizador - Servicio Comunitario SM";
      ClientSize = new Size(560, 380);
      FormBorderStyle = FormBorderStyle.FixedSingle;
      MaximizeBox = false;
      StartPosition = FormStartPosition.CenterScreen;
      AutoScaleMode = AutoScaleMode.Font;
      Font = new Font("Segoe UI", 9F);
      BackColor = Color.FromArgb(245, 247, 250);

      try { Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

      var cabecera = new Panel
      {
        Location = new Point(0, 0),
        Size = new Size(560, 64),
        BackColor = Color.FromArgb(30, 58, 95),
        Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
      };
      Controls.Add(cabecera);

      var titulo = new Label
      {
        Text = "Servicio Comunitario SM",
        Location = new Point(20, 10),
        AutoSize = true,
        Font = new Font("Segoe UI", 15F, FontStyle.Bold),
        ForeColor = Color.White
      };
      cabecera.Controls.Add(titulo);

      var subtitulo = new Label
      {
        Text = "Actualizador de la instalación",
        Location = new Point(22, 39),
        AutoSize = true,
        Font = new Font("Segoe UI", 9F),
        ForeColor = Color.FromArgb(200, 215, 235)
      };
      cabecera.Controls.Add(subtitulo);

      _lblVersionInstalada = new Label
      {
        Text = "Versión instalada: —",
        Location = new Point(22, 78),
        AutoSize = true,
        Font = new Font("Segoe UI", 9.75F)
      };
      Controls.Add(_lblVersionInstalada);

      _lblVersionNueva = new Label
      {
        Text = "Versión nueva: —",
        Location = new Point(320, 78),
        AutoSize = true,
        Font = new Font("Segoe UI", 9.75F)
      };
      Controls.Add(_lblVersionNueva);

      _lblEstado = new Label
      {
        Text = "Iniciando...",
        Location = new Point(22, 102),
        AutoSize = true,
        Font = new Font("Segoe UI", 10F, FontStyle.Bold),
        ForeColor = Color.FromArgb(40, 60, 90)
      };
      Controls.Add(_lblEstado);

      _progreso = new ProgressBar
      {
        Location = new Point(22, 128),
        Size = new Size(516, 8),
        Style = ProgressBarStyle.Marquee,
        MarqueeAnimationSpeed = 30,
        Visible = false
      };
      Controls.Add(_progreso);

      _txtRegistro = new TextBox
      {
        Location = new Point(22, 142),
        Size = new Size(516, 172),
        Multiline = true,
        ReadOnly = true,
        ScrollBars = ScrollBars.Vertical,
        WordWrap = true,
        BackColor = Color.White,
        BorderStyle = BorderStyle.FixedSingle,
        Font = new Font("Consolas", 8.25F)
      };
      Controls.Add(_txtRegistro);

      _btnActualizar = new Button
      {
        Text = "Comprobando...",
        Location = new Point(22, 324),
        Size = new Size(190, 38),
        Font = new Font("Segoe UI", 10F, FontStyle.Bold),
        BackColor = Color.FromArgb(30, 110, 60),
        ForeColor = Color.White,
        FlatStyle = FlatStyle.Flat,
        Enabled = false
      };
      _btnActualizar.FlatAppearance.BorderSize = 0;
      _btnActualizar.Click += BtnActualizarClick;
      Controls.Add(_btnActualizar);

      _btnRegistro = new Button
      {
        Text = "Ver registro",
        Location = new Point(224, 324),
        Size = new Size(120, 38),
        Font = new Font("Segoe UI", 9F)
      };
      _btnRegistro.Click += BtnRegistroClick;
      Controls.Add(_btnRegistro);

      _btnCerrar = new Button
      {
        Text = "Cerrar",
        Location = new Point(438, 324),
        Size = new Size(100, 38),
        Font = new Font("Segoe UI", 9F)
      };
      _btnCerrar.Click += (emisor, evento) => Close();
      Controls.Add(_btnCerrar);

      _progreso.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right;
      _txtRegistro.Anchor = AnchorStyles.Top | AnchorStyles.Bottom |
                            AnchorStyles.Left | AnchorStyles.Right;
      _btnActualizar.Anchor = AnchorStyles.Bottom | AnchorStyles.Left;
      _btnRegistro.Anchor = AnchorStyles.Bottom | AnchorStyles.Left;
      _btnCerrar.Anchor = AnchorStyles.Bottom | AnchorStyles.Right;

      FormClosing += AlCerrarVentana;
      FormClosed += (emisor, evento) => LimpiarPayloadTemporal();
      Shown += (emisor, evento) => IniciarComprobacion();
    }

    private void LeerArgumentos(string[] args)
    {
      for (var i = 0; i < args.Length; i++)
      {
        switch (args[i].ToLowerInvariant())
        {
          case "--app-dir":
            if (++i < args.Length) _appDirForzado = args[i];
            break;
          case "--datos-dir":
            if (++i < args.Length) _datosDirForzado = args[i];
            break;
          case "--manifest":
            if (++i < args.Length) _manifestRuta = args[i];
            break;
          case "--payload":
            if (++i < args.Length) _payloadRuta = args[i];
            break;
        }
      }
    }

    private void IniciarComprobacion()
    {
      if (_trabajando) return;
      _trabajando = true;
      CambiarEstado(Estado.Comprobando);
      _txtRegistro.Clear();
      Escribir("Revisando la instalación...");
      Escribir("");

      EjecutarEnSegundoPlano(Comprobar, AlTerminarComprobacion);
    }

    private sealed class ResultadoComprobacion
    {
      public Manifiesto Manifiesto;
      public Instalacion Instalacion;
      public ResultadoVerificacion Verificacion;
      public string ErrorGeneral;
    }

    private ResultadoComprobacion Comprobar()
    {
      var resultado = new ResultadoComprobacion();
      try
      {
        var manifiesto = Origen.CargarManifiesto(_manifestRuta);
        manifiesto.Validar();
        resultado.Manifiesto = manifiesto;

        if (string.IsNullOrWhiteSpace(_payloadActual))
        {
          _payloadActual = Origen.ExtraerPayload(_payloadRuta);
          if (string.IsNullOrWhiteSpace(_payloadRuta))
            _payloadTemporal = _payloadActual;
        }

        List<string> erroresDeteccion;
        var instalacion = Instalacion.Detectar(_appDirForzado, _datosDirForzado,
          out erroresDeteccion);
        resultado.Instalacion = instalacion;

        if (erroresDeteccion.Count > 0)
        {
          resultado.Verificacion = new ResultadoVerificacion();
          foreach (var error in erroresDeteccion)
            resultado.Verificacion.Errores.Add(error);
          return resultado;
        }

        resultado.Verificacion = Verificaciones.Ejecutar(
          instalacion, manifiesto, _payloadActual);
        return resultado;
      }
      catch (Exception error)
      {
        resultado.ErrorGeneral = error.Message;
        return resultado;
      }
    }

    private void AlTerminarComprobacion(Exception error, object objeto)
    {
      _trabajando = false;
      var resultado = objeto as ResultadoComprobacion;

      if (error != null || resultado == null)
      {
        Escribir("ERROR: " + (error != null ? error.Message : "No se pudo comprobar la instalación."));
        CambiarEstado(Estado.Error);
        return;
      }

      _manifiesto = resultado.Manifiesto;
      _instalacion = resultado.Instalacion;
      _verificacion = resultado.Verificacion;

      if (_manifiesto != null)
        _lblVersionNueva.Text = "Versión nueva: " + _manifiesto.Version;

      if (_instalacion != null)
        _lblVersionInstalada.Text = "Versión instalada: " + _instalacion.VersionInstalada();

      if (!string.IsNullOrWhiteSpace(resultado.ErrorGeneral))
      {
        Escribir("ERROR: " + resultado.ErrorGeneral);
        CambiarEstado(Estado.Error);
        return;
      }

      var sinInstalacion = PareceEquipoSinInstalacion(resultado.Verificacion);
      if (!sinInstalacion)
        ImprimirVerificacion(resultado.Verificacion);

      if (resultado.Verificacion != null && resultado.Verificacion.Ok)
      {
        Escribir("");
        Escribir("Listo para actualizar.");
        CambiarEstado(Estado.Listo);
      }
      else
      {
        if (sinInstalacion)
        {
          _txtRegistro.Clear();
          Escribir("Este equipo no tiene instalado Servicio Comunitario SM.");
          Escribir("");
          Escribir("El actualizador debe ejecutarse en la PC de la institución,");
          Escribir("donde el sistema ya está funcionando.");
        }
        else
        {
          Escribir("");
          Escribir("No se puede actualizar hasta corregir los errores.");
        }
        CambiarEstado(Estado.Error);
        if (sinInstalacion)
          _lblEstado.Text = "Sistema no instalado en este equipo";
      }
    }

    private static bool PareceEquipoSinInstalacion(ResultadoVerificacion verificacion)
    {
      if (verificacion == null) return false;

      foreach (var error in verificacion.Errores)
      {
        if (error.IndexOf("No se encontró la carpeta de la aplicación",
              StringComparison.OrdinalIgnoreCase) >= 0)
          return true;
      }

      return false;
    }

    private void ImprimirVerificacion(ResultadoVerificacion verificacion)
    {
      if (verificacion == null) return;

      foreach (var paso in verificacion.Pasos)
        Escribir("OK:    " + paso);

      if (verificacion.Avisos.Count > 0)
      {
        Escribir("");
        Escribir("Avisos:");
        foreach (var aviso in verificacion.Avisos)
          Escribir("AVISO: " + aviso);
      }

      if (verificacion.Errores.Count > 0)
      {
        Escribir("");
        Escribir("Errores:");
        foreach (var error in verificacion.Errores)
          Escribir("ERROR: " + error);
      }
    }

    private void BtnActualizarClick(object emisor, EventArgs evento)
    {
      if (_trabajando) return;

      if (_estado == Estado.Error || _estado == Estado.Inicial)
      {
        IniciarComprobacion();
        return;
      }

      if (_estado != Estado.Listo || _instalacion == null || _manifiesto == null)
        return;

      var mensaje =
        "Se actualizará de la versión " + _instalacion.VersionInstalada() +
        " a la versión " + _manifiesto.Version + "." + Environment.NewLine + Environment.NewLine +
        "El sistema no estará disponible durante unos segundos." + Environment.NewLine +
        "Los datos, el .env y los archivos adjuntos no se modifican." + Environment.NewLine +
        Environment.NewLine + "¿Continuar?";

      var respuesta = MessageBox.Show(this, mensaje, "Confirmar actualización",
        MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2);

      if (respuesta == DialogResult.Yes)
        IniciarAplicacion();
    }

    private void IniciarAplicacion()
    {
      if (_trabajando || _instalacion == null || _manifiesto == null ||
          string.IsNullOrWhiteSpace(_payloadActual))
        return;

      _trabajando = true;
      CambiarEstado(Estado.Aplicando);
      Escribir("");
      Escribir("Iniciando actualización...");

      var instalacion = _instalacion;
      var manifiesto = _manifiesto;
      var payload = _payloadActual;

      EjecutarEnSegundoPlano(
        () =>
        {
          var registro = new Registro(instalacion.DirectorioDatos, manifiesto.Version,
            mensaje => EscribirSeguro(mensaje));
          _logRuta = registro.Ruta;

          var aplicador = new Aplicador(instalacion, manifiesto, payload, registro);
          aplicador.Aplicar();
          return registro.Ruta;
        },
        AlTerminarAplicacion);
    }

    private void AlTerminarAplicacion(Exception error, object objeto)
    {
      _trabajando = false;

      if (error == null)
      {
        Escribir("");
        Escribir("Actualización completada. Versión instalada: " + _manifiesto.Version);
        CambiarEstado(Estado.Completado);

        MessageBox.Show(this,
          "El sistema quedó actualizado a la versión " + _manifiesto.Version + ".",
          "Actualización completada", MessageBoxButtons.OK, MessageBoxIcon.Information);
        return;
      }

      Escribir("");
      Escribir(error.Message);
      CambiarEstado(Estado.Error);

      var detalle = error.Message;
      if (!string.IsNullOrWhiteSpace(_logRuta))
        detalle += Environment.NewLine + Environment.NewLine + "Registro: " + _logRuta;

      MessageBox.Show(this, detalle, "No se pudo actualizar",
        MessageBoxButtons.OK, MessageBoxIcon.Error);
    }

    private void CambiarEstado(Estado estado)
    {
      _estado = estado;
      _progreso.Visible = estado == Estado.Comprobando || estado == Estado.Aplicando;
      switch (estado)
      {
        case Estado.Comprobando:
          _lblEstado.Text = "Revisando la instalación...";
          _lblEstado.ForeColor = Color.FromArgb(30, 90, 160);
          _btnActualizar.Text = "Comprobando...";
          _btnActualizar.Enabled = false;
          _btnCerrar.Enabled = true;
          break;

        case Estado.Listo:
          _lblEstado.Text = "Listo para actualizar";
          _lblEstado.ForeColor = Color.FromArgb(22, 120, 60);
          _btnActualizar.Text = "Actualizar";
          _btnActualizar.Enabled = true;
          _btnCerrar.Enabled = true;
          break;

        case Estado.Error:
          _lblEstado.Text = "No se puede actualizar";
          _lblEstado.ForeColor = Color.FromArgb(170, 40, 40);
          _btnActualizar.Text = "Revisar de nuevo";
          _btnActualizar.Enabled = true;
          _btnCerrar.Enabled = true;
          break;

        case Estado.Aplicando:
          _lblEstado.Text = "Actualizando... no cierres esta ventana";
          _lblEstado.ForeColor = Color.FromArgb(30, 90, 160);
          _btnActualizar.Text = "Actualizando...";
          _btnActualizar.Enabled = false;
          _btnCerrar.Enabled = false;
          break;

        case Estado.Completado:
          _lblEstado.Text = "Actualización completada";
          _lblEstado.ForeColor = Color.FromArgb(22, 120, 60);
          _btnActualizar.Text = "Actualizado";
          _btnActualizar.Enabled = false;
          _btnCerrar.Enabled = true;
          break;

        default:
          _lblEstado.Text = "Iniciando...";
          _btnActualizar.Enabled = false;
          break;
      }

      if (estado == Estado.Listo || estado == Estado.Error || estado == Estado.Completado)
        AjustarAlContenido();
    }

    /// <summary>
    /// Ajusta la ventana al texto realmente visible, con topes para no tapar la
    /// pantalla. El ancho y el alto se calculan según el contenido del registro.
    /// </summary>
    private void AjustarAlContenido()
    {
      var lineas = _txtRegistro.Lines;
      if (lineas == null || lineas.Length == 0) lineas = new[] { " " };

      // Primero estimamos el ancho según la línea más larga (sin ajustar).
      var anchoMaxLinea = 0;
      foreach (var linea in lineas)
      {
        var texto = string.IsNullOrEmpty(linea) ? " " : linea;
        var medida = TextRenderer.MeasureText(texto, _txtRegistro.Font,
          new Size(int.MaxValue, int.MaxValue),
          TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine);
        if (medida.Width > anchoMaxLinea) anchoMaxLinea = medida.Width;
      }

      // Ancho de ventana = texto + márgenes/borde/barra + padding lateral.
      // Mínimo para que quepan los botones (22+190+12+120+gap+100+22 = 466).
      var anchoVentana = Math.Max(500, Math.Min(680, anchoMaxLinea + 70));
      var anchoTexto = anchoVentana - 66; // 22 izq + 22 der + borde/barra

      var altoTexto = 0;
      foreach (var linea in lineas)
      {
        var texto = string.IsNullOrEmpty(linea) ? " " : linea;
        var medida = TextRenderer.MeasureText(texto, _txtRegistro.Font,
          new Size(anchoTexto, int.MaxValue),
          TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix |
          TextFormatFlags.TextBoxControl);
        altoTexto += medida.Height;
      }

      // Límites: al menos 6 líneas, como máximo 16 líneas visibles.
      var altoLinea = _txtRegistro.Font.Height + 2;
      var minimoRegistro = altoLinea * 6 + 8;
      var maximoRegistro = altoLinea * 16 + 8;
      var altoRegistro = Math.Max(minimoRegistro, Math.Min(maximoRegistro, altoTexto + 16));

      // 142 (inicio registro) + alto registro + 10 (gap) + 38 (botón) + 18 (margen inferior)
      var alto = 142 + altoRegistro + 66;

      ClientSize = new Size(anchoVentana, alto);
    }

    private void BtnRegistroClick(object emisor, EventArgs evento)
    {
      try
      {
        if (!string.IsNullOrWhiteSpace(_logRuta) && File.Exists(_logRuta))
        {
          Process.Start("explorer.exe", "/select,\"" + _logRuta + "\"");
          return;
        }

        var datos = _instalacion != null
          ? _instalacion.DirectorioDatos
          : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
              "ServicioComunitario", "datos");
        var logs = Path.Combine(datos, "logs");

        if (Directory.Exists(logs))
          Process.Start("explorer.exe", logs);
        else
          MessageBox.Show(this, "Todavía no hay registros de actualización.",
            "Ver registro", MessageBoxButtons.OK, MessageBoxIcon.Information);
      }
      catch (Exception error)
      {
        MessageBox.Show(this, "No se pudo abrir el registro: " + error.Message,
          "Ver registro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
      }
    }

    private void AlCerrarVentana(object emisor, FormClosingEventArgs evento)
    {
      if (!_trabajando) return;

      evento.Cancel = true;
      MessageBox.Show(this,
        "Esperá a que termine la actualización. Cerrar la ventana ahora podría dejar " +
        "el sistema detenido.",
        "Actualización en curso", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    private void LimpiarPayloadTemporal()
    {
      if (string.IsNullOrWhiteSpace(_payloadTemporal)) return;

      try { if (File.Exists(_payloadTemporal)) File.Delete(_payloadTemporal); } catch { }
      _payloadTemporal = null;
    }

    private void EjecutarEnSegundoPlano(Func<object> trabajo, Action<Exception, object> alTerminar)
    {
      var trabajador = new BackgroundWorker();

      trabajador.DoWork += (emisor, evento) =>
      {
        try
        {
          evento.Result = trabajo();
        }
        catch (Exception error)
        {
          evento.Result = error;
        }
      };

      trabajador.RunWorkerCompleted += (emisor, evento) =>
      {
        var error = evento.Result as Exception;
        var resultado = error == null ? evento.Result : null;
        try
        {
          alTerminar(error, resultado);
        }
        finally
        {
          trabajador.Dispose();
        }
      };

      trabajador.RunWorkerAsync();
    }

    private void Escribir(string mensaje)
    {
      var linea = string.IsNullOrEmpty(mensaje)
        ? Environment.NewLine
        : DateTime.Now.ToString("HH:mm:ss") + "  " + mensaje + Environment.NewLine;

      _txtRegistro.AppendText(linea);
    }

    private void EscribirSeguro(string mensaje)
    {
      if (IsDisposed) return;

      if (InvokeRequired)
      {
        try { BeginInvoke(new Action<string>(EscribirSeguro), mensaje); } catch { }
        return;
      }

      Escribir(mensaje);
    }
  }
}
