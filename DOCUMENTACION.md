# NOVA BANCO · Documentación del Cajero Automático Bancario

**Responsable:** Alma Jessica Toribio Segura  
**Lenguaje:** Python 3.12 (solo biblioteca estándar: `http.server`, `tkinter`, `json`, `dataclasses`, `datetime` + `pytest` para pruebas)  
**Cuenta principal de demostración:** Titular `Jessica Toribio` · Cuenta `2026-1214` · NIP `1214` · Saldo inicial `$15,000.00 MXN`

---

## 1. Descripción general

NOVA BANCO es una aplicación funcional de cajero automático bancario escrita en puro Python. Permite autenticarse con número de cuenta y NIP, consultar saldo y límite diario en tiempo real, retirar efectivo con desglose óptimo de billetes mexicanos (`$500`, `$200` y `$100`), depositar efectivo en cuentas activas, revisar el estado de cuenta y generar comprobantes bancarios imprimibles.

---

## 2. Reglas de negocio (RN)

- RN-01: El monto mínimo para realizar un retiro de efectivo es de 100 pesos.
- RN-02: Solo se permite retirar cantidades que sean múltiplos exactos de 100 pesos, ya que el dispensador únicamente maneja billetes de 100, 200 y 500 pesos.
- RN-03: En una sola transacción de retiro, el monto máximo permitido es de 5,000 pesos.
- RN-04: Ningún cliente puede retirar más de 8,000 pesos acumulados en un mismo día calendario con la misma cuenta.
- RN-05: Si el saldo disponible en la cuenta es inferior al monto solicitado, el retiro debe cancelarse inmediatamente porque no se permite sobregiro ni saldo negativo.
- RN-06: Si se introduce un NIP erróneo 3 veces consecutivas, la cuenta queda bloqueada de forma preventiva y no puede operar.
- RN-07: Cuando se introduce el NIP correcto en una cuenta activa, el contador de intentos fallidos se reinicia a cero.
- RN-08: El monto mínimo permitido para un depósito en efectivo es de 50 pesos.
- RN-09: En una sola transacción de depósito no se aceptan más de 10,000 pesos en efectivo.
- RN-10: Bajo ninguna circunstancia se aceptan retiros ni depósitos dirigidos a una cuenta en estado bloqueado.
- RN-11: Ninguna cuenta puede realizar más de 3 retiros de efectivo en un mismo día calendario.

---

## 3. Requerimientos funcionales (RF)

- RF-01: El sistema debe autenticar al cuentahabiente mediante número de cuenta y NIP de 4 dígitos antes de permitirle operar.
- RF-02: El sistema debe bloquear automáticamente la cuenta al acumular 3 intentos fallidos consecutivos de NIP y rechazar futuros accesos.
- RF-03: El sistema debe mostrar el saldo disponible de la cuenta, el efectivo disponible en el cajero y el avance del límite diario de retiro de 8,000 pesos.
- RF-04: El sistema debe permitir realizar retiros de efectivo validando todas las reglas de negocio y calculando el menor número de billetes de 500, 200 y 100 pesos.
- RF-05: El sistema debe permitir realizar depósitos en efectivo en cuentas activas dentro del rango de 50 a 10,000 pesos, actualizando el saldo al instante.
- RF-06: El sistema debe registrar cada operación exitosa con folio, fecha, hora, tipo, detalle y monto en un estado de cuenta filtrable por retiros o depósitos.
- RF-07: El sistema debe generar un comprobante bancario por operación con folio, titular, cuenta, monto, billetes dispensados y saldo resultante.
- RF-08: El sistema debe permitir consultar las reglas de negocio y los límites vigentes (RN-01 a RN-11) desde la propia interfaz. La documentación técnica (requerimientos, pruebas y defectos de verificación) es interna y se entrega aparte en `DOCUMENTACION.md`; no se publica en la interfaz del cajero.
- RF-09: El sistema debe ofrecer una opción para reiniciar los datos de demostración (saldos, historial y bloqueos) a su estado inicial.
- RF-10: El sistema debe ejecutar las mismas reglas de negocio tanto desde la interfaz web (`app_web.py`), la interfaz de escritorio en Tkinter (`interfaz.py`) y la demostración por consola (`demo.py`).

---

## 4. Requerimientos no funcionales (RNF)

- RNF-01: El sistema debe ejecutarse en Python 3.12 o superior utilizando exclusivamente la biblioteca estándar sin requerir dependencias externas para su operación.
- RNF-02: Ninguna operación rechazada por una regla de negocio debe modificar parcialmente el saldo de la cuenta, el efectivo del cajero ni el total retirado del día.
- RNF-03: Las operaciones concurrentes del servidor web deben proteger el estado compartido mediante exclusión mutua (`threading.Lock`).
- RNF-04: La interfaz debe enmascarar el NIP ingresado, ofrecer ocultamiento de saldo y presentar mensajes de error claros en español.
- RNF-05: Todas las validaciones y operaciones en memoria deben responder en menos de 50 milisegundos en entorno local.
- RNF-06: El código debe mantener separación por capas entre el dominio (`cajero/`), las pruebas (`tests/`) y las interfaces (`app_web.py`, `interfaz.py`, `demo.py`).
- RNF-07: La lógica de negocio debe estar respaldada por pruebas unitarias automatizadas ejecutables con `pytest`.

---

## 5. Cómo ejecutar el proyecto y cuentas de acceso

### Cuentas precargadas
- **Jessica Toribio (principal):** Cuenta `2026-1214` · NIP `1214` · Saldo inicial `$15,000.00`
- **Laura Morales:** Cuenta `1234-5678` · NIP `4321` · Saldo inicial `$12,500.00`
- **Carlos Mendoza:** Cuenta `8765-4321` · NIP `9999` · Saldo inicial `$2,000.00`
- **Sofía Ramírez:** Cuenta `5555-1111` · NIP `1234` · Saldo inicial `$18,500.00`

### Comandos de ejecución
```bash
python app_web.py       # Interfaz web bancaria en http://localhost:8000
python interfaz.py      # Interfaz gráfica de escritorio en Tkinter
python demo.py          # Demostración en terminal
python -m pytest -v     # Suite de 56 pruebas (dominio + API web) en verde
```

---

## 6. Defectos sembrados para verificación en Sentinels

Los siguientes defectos fueron sembrados de forma controlada y documentada (sin impedir la ejecución del sistema ni las pruebas unitarias) para comprobar que Sentinels los detecta en el análisis estático y con IA:

| # | Categoría | Archivo y línea | Defecto sembrado | Qué debe detectar Sentinels |
|---|---|---|---|---|
| 1 | **Seguridad (Crítica)** | `cajero/operaciones.py`, líneas 186–188 | Función `ejecutar_diagnostico_soporte()` ejecuta `eval(input("Expresión de diagnóstico: "))`. | Inyección / ejecución arbitraria de código mediante `eval()` sobre entrada externa (RF-13). |
| 2 | **Seguridad (Alta)** | `cajero/operaciones.py`, línea 183 | Constante `CLAVE_ADMIN_BOVEDA = "Zk9mP4xQ7vL2nR8wT5yB3cF6"` escrita en texto claro en el código fuente. | Secreto / credencial de alta entropía hardcodeada en el código (RF-15). |
| 3 | **Buenas prácticas** | `cajero/cuenta.py`, línea 3 y `cajero/operaciones.py`, líneas 191–199 | `import os` sin uso en `cuenta.py`, y función `calcular_auditoria_legada()` que nadie llama con bloque `except Exception: pass` silencioso en `operaciones.py`. | Importación sin uso (`ruff F401`), código muerto (`codigo-muerto`) y manejo silencioso de excepciones (`except-silencioso`) (RF-09, RF-11). |
| 4 | **Optimización** | `cajero/operaciones.py`, líneas 202–208 | Función `generar_resumen_texto()` recorre con `for i in range(len(registros))` y concatena cadenas con `resumen += ...` dentro del bucle. | Uso innecesario de `range(len(...))` (`range-len`) y concatenación de texto con `+=` en bucle (`concatenacion-en-bucle`) en lugar de `"".join()` (RF-18). |
| 5 | **Regla de negocio incumplida** | `cajero/operaciones.py`, líneas 71–137 (`retirar_efectivo`) | El código incumple **`RN-11`** (*«Ninguna cuenta puede realizar más de 3 retiros de efectivo en un mismo día calendario»*): solo controla el monto acumulado de `$8,000` diarios, pero no lleva contador ni bloquea un 4to retiro en el mismo día. | Incumplimiento de la regla de negocio `RN-11` al analizar contexto / «Probar una regla» con IA. |
