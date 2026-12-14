using System;
using System.IO;
using System.Reflection;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;

namespace ServicioComunitario.Actualizador
{
  /// <summary>
  /// Contrato del paquete de actualización. Lo genera build_updater.ps1 y el
  /// actualizador lo lee antes de tocar la instalación.
  /// </summary>
  [DataContract]
  public sealed class Manifiesto
  {
    [DataMember(Name = "formato")] public int Formato { get; set; }
    [DataMember(Name = "version")] public string Version { get; set; }
    [DataMember(Name = "commit")] public string Commit { get; set; }
    [DataMember(Name = "fecha")] public string Fecha { get; set; }
    [DataMember(Name = "min_version")] public string VersionMinima { get; set; }
    [DataMember(Name = "python")] public string Python { get; set; }
    [DataMember(Name = "health")] public string Health { get; set; }
    [DataMember(Name = "database")] public string BaseDatos { get; set; }
    [DataMember(Name = "db_impact_sha256")] public string HashImpactoBaseDatos { get; set; }
    [DataMember(Name = "requirements_sha256")] public string HashRequirements { get; set; }
    [DataMember(Name = "env_required")] public string[] EnvRequerido { get; set; }
    [DataMember(Name = "wheels")] public bool IncluyeWheels { get; set; }
    [DataMember(Name = "payload_sha256")] public string HashPayload { get; set; }
    [DataMember(Name = "notas")] public string Notas { get; set; }

    public static Manifiesto Cargar(string ruta)
    {
      using (var stream = File.OpenRead(ruta))
      {
        return Deserializar(stream);
      }
    }

    public static Manifiesto CargarDeRecurso(string nombre)
    {
      var assembly = Assembly.GetExecutingAssembly();
      using (var stream = assembly.GetManifestResourceStream(nombre))
      {
        if (stream == null)
        {
          throw new InvalidOperationException(
            "El ejecutable no contiene el recurso '" + nombre + "'. Recursos disponibles: " +
            string.Join(", ", assembly.GetManifestResourceNames()));
        }
        return Deserializar(stream);
      }
    }

    private static Manifiesto Deserializar(Stream stream)
    {
      var serializador = new DataContractJsonSerializer(typeof(Manifiesto));
      var manifiesto = (Manifiesto)serializador.ReadObject(stream);
      if (manifiesto == null)
      {
        throw new InvalidOperationException("El manifiesto está vacío o no es JSON válido.");
      }
      return manifiesto;
    }

    public void Validar()
    {
      if (Formato != 1)
        throw new InvalidOperationException("Formato de manifiesto no soportado: " + Formato);

      if (string.IsNullOrWhiteSpace(Version))
        throw new InvalidOperationException("El manifiesto no indica la versión del paquete.");

      System.Version version;
      if (!System.Version.TryParse(Version, out version))
        throw new InvalidOperationException("La versión del manifiesto no es válida: " + Version);

      if (!string.IsNullOrWhiteSpace(VersionMinima))
      {
        System.Version minima;
        if (!System.Version.TryParse(VersionMinima, out minima))
          throw new InvalidOperationException("La versión mínima del manifiesto no es válida: " + VersionMinima);
      }

      if (string.IsNullOrWhiteSpace(BaseDatos))
        BaseDatos = "none";

      if (!string.Equals(BaseDatos, "none", StringComparison.OrdinalIgnoreCase))
      {
        throw new InvalidOperationException(
          "Este paquete declara cambios de base de datos ('" + BaseDatos +
          "'). El actualizador normal no los aplica: requiere un procedimiento aparte.");
      }

      if (EnvRequerido == null) EnvRequerido = new string[0];
      if (string.IsNullOrWhiteSpace(Health)) Health = "/health";
      if (string.IsNullOrWhiteSpace(Python)) Python = "3.11";
    }
  }
}
