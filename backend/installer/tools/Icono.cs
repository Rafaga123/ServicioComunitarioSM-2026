// Convierte el logo institucional PNG en un ICO multi-tamaño compatible con
// Inno Setup, el Administrador de tareas y el Explorador de Windows.
// Se compila en memoria desde build_release.ps1 con el .NET Framework de Windows.

using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

namespace ServicioComunitario
{
  public static class Icono
  {
    private static readonly int[] Tamanos = { 16, 24, 32, 48, 64, 128, 256 };

    public static void Convertir(string origen, string destino)
    {
      using (Image imagen = Image.FromFile(origen))
      using (FileStream salida = new FileStream(destino, FileMode.Create, FileAccess.Write))
      using (BinaryWriter writer = new BinaryWriter(salida))
      {
        List<byte[]> bloques = new List<byte[]>();
        foreach (int tamano in Tamanos)
        {
          using (Bitmap bitmap = Redimensionar(imagen, tamano))
          {
            bloques.Add(AEntradaIco(bitmap));
          }
        }

        // ICONDIR: reservado, tipo icono, cantidad de imágenes.
        writer.Write((ushort)0);
        writer.Write((ushort)1);
        writer.Write((ushort)bloques.Count);

        int desplazamiento = 6 + (16 * bloques.Count);
        for (int i = 0; i < bloques.Count; i++)
        {
          byte lado = Tamanos[i] == 256 ? (byte)0 : (byte)Tamanos[i];
          writer.Write(lado);              // ancho
          writer.Write(lado);              // alto
          writer.Write((byte)0);           // colors (256+)
          writer.Write((byte)0);           // reservado
          writer.Write((ushort)1);         // planos
          writer.Write((ushort)32);        // bits por pixel
          writer.Write((uint)bloques[i].Length);
          writer.Write((uint)desplazamiento);
          desplazamiento += bloques[i].Length;
        }

        foreach (byte[] bloque in bloques)
        {
          writer.Write(bloque);
        }
      }
    }

    private static Bitmap Redimensionar(Image imagen, int tamano)
    {
      Bitmap bitmap = new Bitmap(tamano, tamano, PixelFormat.Format32bppArgb);
      using (Graphics g = Graphics.FromImage(bitmap))
      {
        g.Clear(Color.Transparent);
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.SmoothingMode = SmoothingMode.HighQuality;
        g.PixelOffsetMode = PixelOffsetMode.HighQuality;
        g.CompositingQuality = CompositingQuality.HighQuality;

        float escala = Math.Min((float)tamano / imagen.Width, (float)tamano / imagen.Height);
        int ancho = Math.Max(1, (int)Math.Round(imagen.Width * escala));
        int alto = Math.Max(1, (int)Math.Round(imagen.Height * escala));
        int x = (tamano - ancho) / 2;
        int y = (tamano - alto) / 2;
        g.DrawImage(imagen, new Rectangle(x, y, ancho, alto));
      }
      return bitmap;
    }

    // Imagen DIB de 32 bits (BGRA) + máscara AND: el formato más compatible.
    private static byte[] AEntradaIco(Bitmap bitmap)
    {
      using (MemoryStream memoria = new MemoryStream())
      using (BinaryWriter writer = new BinaryWriter(memoria))
      {
        int ancho = bitmap.Width;
        int alto = bitmap.Height;
        int filaMascara = ((ancho + 31) / 32) * 4;

        // BITMAPINFOHEADER. Height = alto * 2 (XOR + AND).
        writer.Write((uint)40);
        writer.Write((int)ancho);
        writer.Write((int)(alto * 2));
        writer.Write((ushort)1);
        writer.Write((ushort)32);
        writer.Write((uint)0);   // BI_RGB
        writer.Write((uint)0);   // tamaño de la imagen
        writer.Write((int)0);
        writer.Write((int)0);
        writer.Write((uint)0);
        writer.Write((uint)0);

        // Píxeles de abajo hacia arriba, en BGRA.
        for (int y = alto - 1; y >= 0; y--)
        {
          for (int x = 0; x < ancho; x++)
          {
            Color color = bitmap.GetPixel(x, y);
            writer.Write(color.B);
            writer.Write(color.G);
            writer.Write(color.R);
            writer.Write(color.A);
          }
        }

        // Máscara AND en cero: el alpha del canal de 32 bits define la forma.
        for (int y = 0; y < alto; y++)
        {
          for (int byteIndex = 0; byteIndex < filaMascara; byteIndex++)
          {
            writer.Write((byte)0);
          }
        }

        writer.Flush();
        return memoria.ToArray();
      }
    }
  }
}
