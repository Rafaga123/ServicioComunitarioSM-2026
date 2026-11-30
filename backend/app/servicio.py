"""Punto de entrada del servicio de Windows.

Resuelve el nombre MagicDNS de Tailscale al arrancar para que un cambio de IP
no obligue a reconfigurar el equipo. Siempre corre con un solo worker: el
límite de login y las revocaciones en memoria son por proceso.
"""

import socket

import uvicorn

from app.core import config


def resolver_host() -> str:
  """Devuelve la IP de Tailscale, resolviendo el nombre MagicDNS si existe."""
  nombre = config.SERVICIO_HOSTNAME
  if nombre:
    try:
      return socket.gethostbyname(nombre)
    except OSError:
      print(
        f"No se pudo resolver '{nombre}'; se usa la IP guardada "
        f"({config.SERVICIO_IP})."
      )
  return config.SERVICIO_IP or "127.0.0.1"


def main() -> None:
  host = resolver_host()
  print(
    f"Servicio Comunitario SM en http://{host}:{config.SERVICIO_PORT} "
    f"(workers=1, log={config.LOG_LEVEL})"
  )
  uvicorn.run(
    "app.main:app",
    host=host,
    port=config.SERVICIO_PORT,
    workers=1,
    log_level=config.LOG_LEVEL,
  )


if __name__ == "__main__":
  main()
