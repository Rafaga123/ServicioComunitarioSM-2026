using System;
using System.Net;
using System.Threading;

namespace ServicioComunitario.Actualizador
{
  public interface IVerificadorSalud
  {
    /// <summary>Espera hasta que la URL responda 200 o lanza una excepción.</summary>
    void Esperar(string url);
  }

  public sealed class VerificadorSaludHttp : IVerificadorSalud
  {
    private readonly int _intentos;
    private readonly int _pausaMs;

    public VerificadorSaludHttp(int intentos = 45, int pausaMs = 2000)
    {
      _intentos = intentos;
      _pausaMs = pausaMs;
    }

    public void Esperar(string url)
    {
      string ultimoError = "sin respuesta";
      for (var intento = 1; intento <= _intentos; intento++)
      {
        try
        {
          var request = (HttpWebRequest)WebRequest.Create(url);
          request.Method = "GET";
          request.Timeout = 5000;
          request.ReadWriteTimeout = 5000;
          request.Proxy = null;

          using (var response = (HttpWebResponse)request.GetResponse())
          {
            if (response.StatusCode == HttpStatusCode.OK)
            {
              return;
            }
            ultimoError = "HTTP " + (int)response.StatusCode;
          }
        }
        catch (WebException error)
        {
          ultimoError = error.Message;
          if (error.Response != null)
          {
            try { ultimoError += " (HTTP " + (int)((HttpWebResponse)error.Response).StatusCode + ")"; }
            catch { }
          }
        }
        catch (Exception error)
        {
          ultimoError = error.Message;
        }

        Thread.Sleep(_pausaMs);
      }

      throw new System.TimeoutException(
        "El servicio no respondió correctamente en " + url + ". Último error: " + ultimoError);
    }
  }
}
