using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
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

  internal enum IconoBoton { Ninguno, Recarga, Documento, Cerrar }

  internal static class DibujoUi
  {
    public static GraphicsPath RutaRedondeada(Rectangle rect, int radio)
    {
      var r = Math.Max(1, Math.Min(radio, Math.Min(rect.Width, rect.Height) / 2));
      var d = r * 2;
      var ruta = new GraphicsPath();
      ruta.AddArc(rect.X, rect.Y, d, d, 180, 90);
      ruta.AddArc(rect.Right - d, rect.Y, d, d, 270, 90);
      ruta.AddArc(rect.Right - d, rect.Bottom - d, d, d, 0, 90);
      ruta.AddArc(rect.X, rect.Bottom - d, d, d, 90, 90);
      ruta.CloseFigure();
      return ruta;
    }

    public static void RellenarRedondeado(Graphics g, Rectangle rect, int radio, Color fondo)
    {
      if (rect.Width <= 0 || rect.Height <= 0) return;
      using (var ruta = RutaRedondeada(rect, radio))
      using (var brocha = new SolidBrush(fondo))
      {
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.FillPath(brocha, ruta);
      }
    }

    public static void DibujarBordeRedondeado(Graphics g, Rectangle rect, int radio, Color borde)
    {
      if (rect.Width <= 1 || rect.Height <= 1) return;
      var r = new Rectangle(rect.X, rect.Y, rect.Width - 1, rect.Height - 1);
      using (var ruta = RutaRedondeada(r, radio))
      using (var lapiz = new Pen(borde, 1f))
      {
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.DrawPath(lapiz, ruta);
      }
    }

    public static void DibujarIconoRecarga(Graphics g, Rectangle rect, Color color)
    {
      var s = Math.Min(rect.Width, rect.Height);
      var box = new Rectangle(rect.X + (rect.Width - s) / 2, rect.Y + (rect.Height - s) / 2, s, s);
      var m = Math.Max(2, s / 6);
      var arc = Rectangle.Inflate(box, -m, -m);
      using (var lapiz = new Pen(color, 1.8f))
      {
        lapiz.StartCap = LineCap.Round;
        lapiz.EndCap = LineCap.Round;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.DrawArc(lapiz, arc, -55, 250);
        // Flecha superior derecha
        var p1 = new Point(arc.Right - 1, arc.Y + arc.Height / 3);
        g.DrawLines(lapiz, new[]
        {
          new Point(p1.X - 4, p1.Y - 1),
          p1,
          new Point(p1.X - 1, p1.Y + 4)
        });
      }
    }

    public static void DibujarIconoDocumento(Graphics g, Rectangle rect, Color color)
    {
      g.SmoothingMode = SmoothingMode.AntiAlias;
      var x = rect.X + rect.Width / 4;
      var y = rect.Y + 2;
      var w = rect.Width / 2;
      var h = rect.Height - 4;
      var pliegue = Math.Max(3, w / 3);
      var pts = new[]
      {
        new Point(x, y),
        new Point(x + w - pliegue, y),
        new Point(x + w, y + pliegue),
        new Point(x + w, y + h),
        new Point(x, y + h)
      };
      using (var lapiz = new Pen(color, 1.5f))
      {
        g.DrawPolygon(lapiz, pts);
        g.DrawLine(lapiz, x + w - pliegue, y, x + w - pliegue, y + pliegue);
        g.DrawLine(lapiz, x + w - pliegue, y + pliegue, x + w, y + pliegue);
        var lx1 = x + 3;
        var lx2 = x + w - 3;
        g.DrawLine(lapiz, lx1, y + h / 2, lx2, y + h / 2);
        g.DrawLine(lapiz, lx1, y + h / 2 + 4, lx2 - 2, y + h / 2 + 4);
      }
    }

    public static void DibujarIconoCerrar(Graphics g, Rectangle rect, Color color)
    {
      g.SmoothingMode = SmoothingMode.AntiAlias;
      var m = Math.Max(4, rect.Width / 4);
      using (var lapiz = new Pen(color, 1.6f))
      {
        lapiz.StartCap = LineCap.Round;
        lapiz.EndCap = LineCap.Round;
        g.DrawLine(lapiz, rect.Left + m, rect.Top + m, rect.Right - m, rect.Bottom - m);
        g.DrawLine(lapiz, rect.Right - m, rect.Top + m, rect.Left + m, rect.Bottom - m);
      }
    }
  }

  internal class PanelRedondeado : Panel
  {
    public int Radio { get; set; }
    public Color ColorBorde { get; set; }
    public Color ColorFondo { get; set; }

    public PanelRedondeado()
    {
      Radio = 8;
      ColorBorde = Color.FromArgb(208, 215, 222);
      ColorFondo = Color.White;
      SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
               ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
      UpdateStyles();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
      base.OnPaint(e);
      var rect = new Rectangle(0, 0, Width - 1, Height - 1);
      DibujoUi.RellenarRedondeado(e.Graphics, rect, Radio, ColorFondo);
      DibujoUi.DibujarBordeRedondeado(e.Graphics, rect, Radio, ColorBorde);
    }
  }

  internal sealed class BannerEstado : PanelRedondeado
  {
    private readonly Label _icono;
    private readonly Label _texto;

    public override string Text
    {
      get { return _texto.Text; }
      set { _texto.Text = value; }
    }

    public BannerEstado()
    {
      Radio = 8;
      Height = 40;
      Padding = new Padding(12, 8, 12, 8);

      _icono = new Label
      {
        AutoSize = false,
        Width = 24,
        Dock = DockStyle.Left,
        TextAlign = ContentAlignment.MiddleCenter,
        Font = new Font("Segoe UI Symbol", 10F, FontStyle.Bold),
        BackColor = Color.Transparent
      };

      _texto = new Label
      {
        Dock = DockStyle.Fill,
        TextAlign = ContentAlignment.MiddleLeft,
        Font = new Font("Segoe UI", 9.25F),
        BackColor = Color.Transparent,
        AutoEllipsis = true
      };

      // Orden importante para Dock: agregar Fill primero y Left después,
      // luego traer el ícono al frente para que ocupe el borde izquierdo
      // y el texto use el resto (evita que el inicio quede recortado).
      Controls.Add(_texto);
      Controls.Add(_icono);
      _icono.BringToFront();

      AplicarPaleta(EstadoBanner.Info, "Iniciando...");
    }

    public void AplicarPaleta(EstadoBanner estado, string mensaje)
    {
      Text = mensaje;
      switch (estado)
      {
        case EstadoBanner.Error:
          ColorFondo = Color.FromArgb(253, 236, 236);
          ColorBorde = Color.FromArgb(245, 194, 194);
          _texto.ForeColor = Color.FromArgb(155, 28, 28);
          _icono.ForeColor = Color.FromArgb(185, 28, 28);
          _icono.Text = "⚠";
          break;
        case EstadoBanner.Exito:
          ColorFondo = Color.FromArgb(234, 247, 238);
          ColorBorde = Color.FromArgb(183, 228, 199);
          _texto.ForeColor = Color.FromArgb(22, 101, 52);
          _icono.ForeColor = Color.FromArgb(22, 101, 52);
          _icono.Text = "✔";
          break;
        default:
          ColorFondo = Color.FromArgb(239, 246, 255);
          ColorBorde = Color.FromArgb(191, 219, 254);
          _texto.ForeColor = Color.FromArgb(30, 64, 175);
          _icono.ForeColor = Color.FromArgb(37, 99, 235);
          _icono.Text = "●";
          break;
      }
      BackColor = Parent != null ? Parent.BackColor : SystemColors.Control;
      Invalidate();
    }

    protected override void OnParentBackColorChanged(EventArgs e)
    {
      base.OnParentBackColorChanged(e);
      BackColor = Parent != null ? Parent.BackColor : BackColor;
      Invalidate();
    }
  }

  internal enum EstadoBanner { Info, Exito, Error }

  internal sealed class BotonRedondeado : Button
  {
    public int Radio { get; set; }
    public Color ColorBorde { get; set; }
    public Color ColorFondo { get; set; }
    public Color ColorFondoHover { get; set; }
    public Color ColorFondoPressed { get; set; }
    public Color ColorTexto { get; set; }
    public IconoBoton Icono { get; set; }

    private bool _hover;
    private bool _pressed;

    public BotonRedondeado()
    {
      Radio = 6;
      FlatStyle = FlatStyle.Flat;
      FlatAppearance.BorderSize = 0;
      FlatAppearance.BorderColor = Color.FromArgb(0, 255, 255, 255);
      FlatAppearance.MouseOverBackColor = Color.Transparent;
      FlatAppearance.MouseDownBackColor = Color.Transparent;
      SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
               ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
      UpdateStyles();
      Cursor = Cursors.Hand;
    }

    protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); _hover = true; Invalidate(); }
    protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); _hover = false; _pressed = false; Invalidate(); }
    protected override void OnMouseDown(MouseEventArgs mevent) { base.OnMouseDown(mevent); _pressed = true; Invalidate(); }
    protected override void OnMouseUp(MouseEventArgs mevent) { base.OnMouseUp(mevent); _pressed = false; Invalidate(); }

    protected override void OnPaint(PaintEventArgs e)
    {
      e.Graphics.Clear(Parent != null ? Parent.BackColor : BackColor);
      e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
      var rect = new Rectangle(0, 0, Width - 1, Height - 1);
      var fondo = !Enabled ? Mezclar(ColorFondo, Color.White, 0.45f)
        : _pressed ? ColorFondoPressed
        : _hover ? ColorFondoHover
        : ColorFondo;
      var borde = !Enabled ? Mezclar(ColorBorde, Color.White, 0.4f) : ColorBorde;
      var texto = !Enabled ? Mezclar(ColorTexto, Color.White, 0.45f) : ColorTexto;

      DibujoUi.RellenarRedondeado(e.Graphics, rect, Radio, fondo);
      DibujoUi.DibujarBordeRedondeado(e.Graphics, rect, Radio, borde);

      var xTexto = 16;
      if (Icono != IconoBoton.Ninguno)
      {
        var iconRect = new Rectangle(14, (Height - 16) / 2, 16, 16);
        switch (Icono)
        {
          case IconoBoton.Recarga: DibujoUi.DibujarIconoRecarga(e.Graphics, iconRect, texto); break;
          case IconoBoton.Documento: DibujoUi.DibujarIconoDocumento(e.Graphics, iconRect, texto); break;
          case IconoBoton.Cerrar: DibujoUi.DibujarIconoCerrar(e.Graphics, iconRect, texto); break;
        }
        xTexto = 36;
      }

      var textoRect = new Rectangle(xTexto, 0, Width - xTexto - 12, Height);
      TextRenderer.DrawText(e.Graphics, Text, Font, textoRect, texto,
        TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.EndEllipsis);
    }

    private static Color Mezclar(Color a, Color b, float t)
    {
      t = Math.Max(0, Math.Min(1, t));
      return Color.FromArgb(
        (int)(a.R + (b.R - a.R) * t),
        (int)(a.G + (b.G - a.G) * t),
        (int)(a.B + (b.B - a.B) * t));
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
    private readonly BannerEstado _bannerEstado;
    private readonly Label _lblBadgeVersion;
    private readonly ProgressBar _progreso;
    private readonly PanelRedondeado _contenedorRegistro;
    private readonly TextBox _txtRegistro;
    private readonly BotonRedondeado _btnActualizar;
    private readonly BotonRedondeado _btnRegistro;
    private readonly BotonRedondeado _btnCerrar;

    public VentanaActualizador(string[] args)
    {
      LeerArgumentos(args);

      Text = "Actualizador - Servicio Comunitario SM";
      AutoScaleDimensions = new SizeF(96F, 96F);
      AutoScaleMode = AutoScaleMode.Dpi;
      ClientSize = new Size(720, 500);
      FormBorderStyle = FormBorderStyle.FixedSingle;
      MaximizeBox = false;
      MinimumSize = new Size(640, 440);
      StartPosition = FormStartPosition.CenterScreen;
      Font = new Font("Segoe UI", 9F);
      BackColor = Color.FromArgb(245, 247, 250);

      try { Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

      const int margen = 22;
      var anchoContenido = ClientSize.Width - (margen * 2);

      // ── Cabecera ───────────────────────────────────────────────────────
      var cabecera = new Panel
      {
        Dock = DockStyle.Top,
        Height = 72,
        BackColor = Color.FromArgb(30, 58, 95)
      };
      cabecera.Paint += (s, e) => DibujarCabecera(e.Graphics, cabecera);
      Controls.Add(cabecera);

      var titulo = new Label
      {
        Text = "Servicio Comunitario SM",
        Location = new Point(64, 14),
        AutoSize = true,
        Font = new Font("Segoe UI", 15F, FontStyle.Bold),
        ForeColor = Color.White,
        BackColor = Color.Transparent
      };
      cabecera.Controls.Add(titulo);

      var subtitulo = new Label
      {
        Text = "Actualizador de la instalación",
        Location = new Point(66, 42),
        AutoSize = true,
        Font = new Font("Segoe UI", 9F),
        ForeColor = Color.FromArgb(205, 220, 238),
        BackColor = Color.Transparent
      };
      cabecera.Controls.Add(subtitulo);

      var badgeVersion = new Panel
      {
        Size = new Size(160, 30),
        BackColor = Color.FromArgb(30, 58, 95),
        Anchor = AnchorStyles.Top | AnchorStyles.Right
      };
      badgeVersion.Location = new Point(cabecera.ClientSize.Width - badgeVersion.Width - margen, 21);
      badgeVersion.Paint += (s, e) => DibujarBadgeVersion(e.Graphics, badgeVersion);
      cabecera.Controls.Add(badgeVersion);
      cabecera.Resize += (s, e) =>
      {
        badgeVersion.Left = cabecera.ClientSize.Width - badgeVersion.Width - margen;
      };

      var puntoBadge = new Label
      {
        Text = "●",
        ForeColor = Color.FromArgb(120, 210, 255),
        BackColor = Color.Transparent,
        Font = new Font("Segoe UI", 7F),
        AutoSize = true,
        Location = new Point(10, 7)
      };
      badgeVersion.Controls.Add(puntoBadge);

      _lblBadgeVersion = new Label
      {
        Text = "Versión ...",
        ForeColor = Color.FromArgb(230, 240, 252),
        BackColor = Color.Transparent,
        Font = new Font("Segoe UI", 8.5F),
        AutoSize = true,
        Location = new Point(28, 6)
      };
      badgeVersion.Controls.Add(_lblBadgeVersion);

      // ── Tarjeta de versiones ───────────────────────────────────────────
      var tarjetaVersiones = new PanelRedondeado
      {
        Location = new Point(margen, 88),
        Size = new Size(anchoContenido, 50),
        ColorFondo = Color.White,
        ColorBorde = Color.FromArgb(208, 215, 222),
        Radio = 8,
        Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
      };
      Controls.Add(tarjetaVersiones);

      var iconoInfo = new Label
      {
        Text = "",
        Location = new Point(14, 14),
        Size = new Size(22, 22),
        Font = new Font("Segoe UI", 9F, FontStyle.Bold),
        ForeColor = Color.FromArgb(59, 130, 246),
        BackColor = Color.Transparent
      };
      iconoInfo.Paint += (s, e) =>
      {
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using (var pen = new Pen(Color.FromArgb(147, 197, 253), 1.5f))
        {
          e.Graphics.DrawEllipse(pen, 1, 1, iconoInfo.Width - 3, iconoInfo.Height - 3);
        }
        TextRenderer.DrawText(e.Graphics, "i", iconoInfo.Font,
          new Rectangle(0, 0, iconoInfo.Width, iconoInfo.Height),
          iconoInfo.ForeColor,
          TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
      };
      tarjetaVersiones.Controls.Add(iconoInfo);

      _lblVersionInstalada = new Label
      {
        Text = "Versión instalada: —",
        Location = new Point(42, 16),
        AutoSize = true,
        Font = new Font("Segoe UI", 9.5F),
        ForeColor = Color.FromArgb(55, 65, 81),
        BackColor = Color.Transparent
      };
      tarjetaVersiones.Controls.Add(_lblVersionInstalada);

      _lblVersionNueva = new Label
      {
        Text = "Versión nueva: —",
        Location = new Point(Math.Max(300, anchoContenido / 2), 16),
        AutoSize = true,
        Font = new Font("Segoe UI", 9.5F, FontStyle.Bold),
        ForeColor = Color.FromArgb(30, 90, 168),
        BackColor = Color.Transparent,
        Anchor = AnchorStyles.Top | AnchorStyles.Left
      };
      tarjetaVersiones.Controls.Add(_lblVersionNueva);

      // ── Banner de estado ───────────────────────────────────────────────
      _bannerEstado = new BannerEstado
      {
        Location = new Point(margen, 150),
        Size = new Size(anchoContenido, 40),
        Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
      };
      Controls.Add(_bannerEstado);

      // ── Progreso ───────────────────────────────────────────────────────
      _progreso = new ProgressBar
      {
        Location = new Point(margen, 198),
        Size = new Size(anchoContenido, 6),
        Style = ProgressBarStyle.Marquee,
        MarqueeAnimationSpeed = 30,
        Visible = false,
        Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
      };
      Controls.Add(_progreso);

      // ── Consola de registro (oscura) ───────────────────────────────────
      _contenedorRegistro = new PanelRedondeado
      {
        Location = new Point(margen, 212),
        Size = new Size(anchoContenido, ClientSize.Height - 212 - 72),
        ColorFondo = Color.FromArgb(30, 36, 43),
        ColorBorde = Color.FromArgb(55, 65, 81),
        Radio = 8,
        Padding = new Padding(10),
        Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right
      };
      Controls.Add(_contenedorRegistro);

      _txtRegistro = new TextBox
      {
        Dock = DockStyle.Fill,
        Multiline = true,
        ReadOnly = true,
        ScrollBars = ScrollBars.Vertical,
        WordWrap = true,
        BackColor = Color.FromArgb(30, 36, 43),
        ForeColor = Color.FromArgb(226, 232, 240),
        BorderStyle = BorderStyle.None,
        Font = new Font("Consolas", 9F)
      };
      _contenedorRegistro.Controls.Add(_txtRegistro);

      // ── Botones ────────────────────────────────────────────────────────
      var yBotones = ClientSize.Height - 52;
      _btnActualizar = new BotonRedondeado
      {
        Text = "Comprobando...",
        Location = new Point(margen, yBotones),
        Size = new Size(190, 38),
        Font = new Font("Segoe UI", 9.5F, FontStyle.Bold),
        ColorFondo = Color.FromArgb(27, 122, 67),
        ColorFondoHover = Color.FromArgb(22, 101, 56),
        ColorFondoPressed = Color.FromArgb(18, 84, 47),
        ColorBorde = Color.FromArgb(22, 101, 56),
        ColorTexto = Color.White,
        Icono = IconoBoton.Recarga,
        Enabled = false,
        Anchor = AnchorStyles.Bottom | AnchorStyles.Left
      };
      _btnActualizar.Click += BtnActualizarClick;
      Controls.Add(_btnActualizar);

      _btnRegistro = new BotonRedondeado
      {
        Text = "Ver registro",
        Location = new Point(margen + 202, yBotones),
        Size = new Size(136, 38),
        Font = new Font("Segoe UI", 9F),
        ColorFondo = Color.FromArgb(243, 244, 246),
        ColorFondoHover = Color.FromArgb(229, 231, 235),
        ColorFondoPressed = Color.FromArgb(209, 213, 219),
        ColorBorde = Color.FromArgb(209, 213, 219),
        ColorTexto = Color.FromArgb(55, 65, 81),
        Icono = IconoBoton.Documento,
        Anchor = AnchorStyles.Bottom | AnchorStyles.Left
      };
      _btnRegistro.Click += BtnRegistroClick;
      Controls.Add(_btnRegistro);

      _btnCerrar = new BotonRedondeado
      {
        Text = "Cerrar",
        Location = new Point(ClientSize.Width - margen - 110, yBotones),
        Size = new Size(110, 38),
        Font = new Font("Segoe UI", 9F),
        ColorFondo = Color.White,
        ColorFondoHover = Color.FromArgb(249, 250, 251),
        ColorFondoPressed = Color.FromArgb(243, 244, 246),
        ColorBorde = Color.FromArgb(209, 213, 219),
        ColorTexto = Color.FromArgb(55, 65, 81),
        Icono = IconoBoton.Cerrar,
        Anchor = AnchorStyles.Bottom | AnchorStyles.Right
      };
      _btnCerrar.Click += (emisor, evento) => Close();
      Controls.Add(_btnCerrar);

      // Distribución responsiva: márgenes simétricos y layout vertical explícito.
      Layout += (s, e) => AplicarLayoutCompleto();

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

    private void AplicarLayoutHorizontal()
    {
      AplicarLayoutCompleto();
    }

    private void AplicarLayoutCompleto()
    {
      const int margen = 22;
      const int altoBoton = 38;
      var anchoContenido = ClientSize.Width - (margen * 2);
      if (anchoContenido < 100) return;

      _bannerEstado.Width = anchoContenido;
      _progreso.Width = anchoContenido;
      _contenedorRegistro.Width = anchoContenido;

      // "Versión nueva" se acomoda a la mitad derecha de la tarjeta.
      var tarjeta = _lblVersionNueva.Parent;
      if (tarjeta != null)
      {
        var mitadTarjeta = tarjeta.ClientSize.Width / 2;
        _lblVersionNueva.Left = Math.Max(_lblVersionInstalada.Right + 20, mitadTarjeta);
      }

      // Layout vertical explícito: evita que la consola pise los botones cuando
      // AjustarAlContenido() cambia ClientSize (los anchors Bottom pueden desfasarse).
      int yBotones = ClientSize.Height - margen - altoBoton;
      _btnActualizar.Top = yBotones;
      _btnRegistro.Top = yBotones;
      _btnCerrar.Top = yBotones;

      var altoRegistro = yBotones - _contenedorRegistro.Top - 14;
      if (altoRegistro < 80) altoRegistro = 80;
      _contenedorRegistro.Height = altoRegistro;

      // "Cerrar" va anclado al borde derecho con el mismo margen que el izquierdo.
      _btnCerrar.Left = ClientSize.Width - margen - _btnCerrar.Width;

      // Evitar solapamiento si la ventana queda muy angosta.
      var minimoCerrar = _btnRegistro.Right + 12;
      if (_btnCerrar.Left < minimoCerrar)
        _btnCerrar.Left = minimoCerrar;
    }

    private void DibujarCabecera(Graphics g, Panel cabecera)
    {
      g.SmoothingMode = SmoothingMode.AntiAlias;

      // Ícono: dos flechas circulares (actualización).
      var cx = 36f;
      var cy = 36f;
      var r = 14f;
      using (var lapiz = new Pen(Color.FromArgb(235, 245, 255), 2.2f))
      {
        lapiz.StartCap = LineCap.Round;
        lapiz.EndCap = LineCap.Round;

        g.DrawArc(lapiz, cx - r, cy - r, r * 2, r * 2, -60, 240);
        g.DrawArc(lapiz, cx - r, cy - r, r * 2, r * 2, 120, 240);

        // Punta de flecha 1 (arriba derecha)
        var a1 = new PointF(cx + r * 0.52f, cy - r * 0.86f);
        g.DrawLines(lapiz, new[]
        {
          new PointF(a1.X - 5, a1.Y + 1),
          a1,
          new PointF(a1.X - 1, a1.Y + 6)
        });

        // Punta de flecha 2 (abajo izquierda)
        var a2 = new PointF(cx - r * 0.52f, cy + r * 0.86f);
        g.DrawLines(lapiz, new[]
        {
          new PointF(a2.X + 5, a2.Y - 1),
          a2,
          new PointF(a2.X + 1, a2.Y - 6)
        });
      }
    }

    private void DibujarBadgeVersion(Graphics g, Panel badge)
    {
      g.SmoothingMode = SmoothingMode.AntiAlias;
      var rect = new Rectangle(0, 0, badge.Width - 1, badge.Height - 1);
      using (var ruta = DibujoUi.RutaRedondeada(rect, 15))
      using (var fondo = new SolidBrush(Color.FromArgb(53, 83, 122)))
      using (var borde = new Pen(Color.FromArgb(95, 130, 175), 1f))
      {
        g.FillPath(fondo, ruta);
        g.DrawPath(borde, ruta);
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
      {
        _lblVersionNueva.Text = "Versión nueva: " + _manifiesto.Version;
        _lblBadgeVersion.Text = "Versión " + _manifiesto.Version;
      }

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
          _bannerEstado.AplicarPaleta(EstadoBanner.Error,
            "No se puede actualizar — Sistema no instalado en este equipo");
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
          _bannerEstado.AplicarPaleta(EstadoBanner.Info, "Revisando la instalación...");
          _btnActualizar.Text = "Comprobando...";
          _btnActualizar.Icono = IconoBoton.Recarga;
          _btnActualizar.Enabled = false;
          _btnCerrar.Enabled = true;
          break;

        case Estado.Listo:
          _bannerEstado.AplicarPaleta(EstadoBanner.Exito, "Listo para actualizar");
          _btnActualizar.Text = "Actualizar";
          _btnActualizar.Icono = IconoBoton.Recarga;
          _btnActualizar.Enabled = true;
          _btnCerrar.Enabled = true;
          break;

        case Estado.Error:
          _bannerEstado.AplicarPaleta(EstadoBanner.Error,
            "No se puede actualizar — Revisá los detalles del registro");
          _btnActualizar.Text = "Revisar de nuevo";
          _btnActualizar.Icono = IconoBoton.Recarga;
          _btnActualizar.Enabled = true;
          _btnCerrar.Enabled = true;
          break;

        case Estado.Aplicando:
          _bannerEstado.AplicarPaleta(EstadoBanner.Info,
            "Actualizando... no cierres esta ventana");
          _btnActualizar.Text = "Actualizando...";
          _btnActualizar.Icono = IconoBoton.Recarga;
          _btnActualizar.Enabled = false;
          _btnCerrar.Enabled = false;
          break;

        case Estado.Completado:
          _bannerEstado.AplicarPaleta(EstadoBanner.Exito, "Actualización completada");
          _btnActualizar.Text = "Actualizado";
          _btnActualizar.Icono = IconoBoton.Recarga;
          _btnActualizar.Enabled = false;
          _btnCerrar.Enabled = true;
          break;

        default:
          _bannerEstado.AplicarPaleta(EstadoBanner.Info, "Iniciando...");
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

      // Ancho de ventana = texto + márgenes + padding interno del contenedor + barra.
      var anchoVentana = Math.Max(680, Math.Min(900, anchoMaxLinea + 120));
      var anchoTexto = anchoVentana - 44 - _contenedorRegistro.Padding.Horizontal - 24;

      var altoTexto = 0;
      foreach (var linea in lineas)
      {
        var texto = string.IsNullOrEmpty(linea) ? " " : linea;
        var medida = TextRenderer.MeasureText(texto, _txtRegistro.Font,
          new Size(Math.Max(200, anchoTexto), int.MaxValue),
          TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix |
          TextFormatFlags.TextBoxControl);
        altoTexto += medida.Height;
      }

      var altoLinea = _txtRegistro.Font.Height + 2;
      var minimoRegistro = altoLinea * 6 + _contenedorRegistro.Padding.Vertical + 8;
      var maximoRegistro = altoLinea * 16 + _contenedorRegistro.Padding.Vertical + 8;
      var altoRegistro = Math.Max(minimoRegistro, Math.Min(maximoRegistro,
        altoTexto + _contenedorRegistro.Padding.Vertical + 16));

      // 212 (inicio contenedor) + alto registro + 14 (gap) + 38 (botón) + 22 (margen inferior)
      var alto = 212 + altoRegistro + 14 + 38 + 22;

      ClientSize = new Size(anchoVentana, alto);
      AplicarLayoutCompleto();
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
