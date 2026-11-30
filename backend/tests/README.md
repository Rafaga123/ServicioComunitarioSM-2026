# Pruebas del backend

Ejecutar desde `backend/`:

```bash
pip install -r requirements-dev.txt
python -m pytest -q            # SQLite en memoria, sin tocar la BD del .env
```

Para incluir el smoke de PostgreSQL, usa una base **desechable** (el nombre debe contener `test`):

```bash
TEST_DATABASE_URL=postgresql+psycopg://usuario:clave@127.0.0.1:5432/servicio_test \
  python -m pytest -m integration -q
```

Sin `TEST_DATABASE_URL` esos 3 tests se omiten. Cada prueba construye su propio esquema, semilla, usuarios y datos mínimos; las fixtures nunca ejecutan el `lifespan` de la app, así que no conectan con la base configurada en `.env`.

| Archivo | Cubre |
| --- | --- |
| `test_matriz_permisos.py` | roles, niveles y accesos admin/coord./secretaría |
| `test_catalogos_reportes.py` | artículos, reglas de reportes y PDF bajo demanda |
| `test_periodos_cierres.py` | periodos por nivel, cierres independientes y sin PDFs |
| `test_reutilizacion_pdfs.py` | firma, `REUTILIZAR`, versionado `_v2` y flag `False` |
| `test_integracion_postgres.py` | los mismos contratos sobre PostgreSQL |
