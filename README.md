# NOVA BANCO · Cajero Automático Bancario (Python)

Aplicación funcional de cajero automático bancario en puro Python 3.12 (sin dependencias externas), con interfaz web, interfaz de escritorio en Tkinter, demostración por consola y **56 pruebas unitarias en pytest**.

- **Autora:** Alma Jessica Toribio Segura
- **Cuenta principal de demostración:** 2026-1214 (Titular: Jessica Toribio, NIP: 1214, Saldo inicial: $15,000.00 MXN)

## Cómo ejecutar
`ash
python app_web.py       # Interfaz web en http://localhost:8000 (lista para Render/nube con HOST=0.0.0.0 y PORT)
python interfaz.py      # Interfaz de escritorio en Tkinter
python demo.py          # Demostración en consola
python -m pytest -v     # 56 pruebas unitarias (dominio + API web)
`

Consulta [DOCUMENTACION.md](DOCUMENTACION.md) para ver todas las reglas de negocio (RN-01 a RN-11), requerimientos funcionales (RF-01 a RF-10), requerimientos no funcionales (RNF-01 a RNF-07) y la tabla de defectos sembrados para verificación en Sentinels.
