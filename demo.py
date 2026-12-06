"""Demostración interactiva del cajero automático bancario (SP9-A12)."""

from datetime import date
from cajero import (
    CajeroAutomatico,
    Cuenta,
    PinInvalidoError,
    CuentaBloqueadaError,
    LimiteDiarioExcedidoError,
    LimiteOperacionExcedidoError,
)


def ejecutar_demostracion() -> None:
    print("=" * 60)
    print("  DEMOSTRACION DE CAJERO AUTOMATICO BANCARIO")
    print("=" * 60)

    cajero = CajeroAutomatico(saldo_cajero=50000.0)
    cuenta_principal = Cuenta("2026-1214", "Jessica Toribio", "1214", 15000.0)
    cuenta_carlos = Cuenta("8765-4321", "Carlos Mendoza", "9999", 2000.0)
    cajero.registrar_cuenta(cuenta_principal)
    cajero.registrar_cuenta(cuenta_carlos)
    hoy = date.today()

    # Paso 1: Saldo inicial
    print(f"\n[Paso 1] Titular: {cuenta_principal.titular} | Saldo: ${cuenta_principal.saldo:,.2f}")

    # Paso 2: Retiro exitoso y dispensación
    print("\n[Paso 2] Retiro exitoso dentro de limites ($1,700 pesos):")
    billetes = cajero.retirar_efectivo("2026-1214", "1214", 1700.0, fecha_operacion=hoy)
    print(f"  [OK] Retiro completado. Billetes: {billetes} | Saldo: ${cuenta_principal.saldo:,.2f}")

    # Paso 3: Retiro rechazado por límite por operación individual ($5,500 > $5,000)
    print("\n[Paso 3] Intento de retiro excediendo limite por operacion ($5,500 pesos):")
    try:
        cajero.retirar_efectivo("2026-1214", "1214", 5500.0, fecha_operacion=hoy)
    except LimiteOperacionExcedidoError as e:
        print(f"  [OK] Rechazado por regla de negocio: {e}")

    # Paso 4: Segundo retiro exitoso ($4,000) e intento de superar límite diario ($8,000)
    print("\n[Paso 4] Acumulacion de retiros diarios (limite de $8,000):")
    cajero.retirar_efectivo("2026-1214", "1214", 4000.0, fecha_operacion=hoy)
    print(f"  [OK] Retiro acumulado hoy: ${cajero.obtener_total_retirado_hoy('2026-1214', hoy):,.2f}")
    try:
        cajero.retirar_efectivo("2026-1214", "1214", 3000.0, fecha_operacion=hoy)
    except LimiteDiarioExcedidoError as e:
        print(f"  [OK] Rechazado por limite diario: {e}")

    # Paso 5: Depósito en efectivo ($2,500)
    print("\n[Paso 5] Deposito en efectivo ($2,500):")
    nuevo_saldo = cajero.depositar_efectivo("2026-1214", 2500.0, fecha_operacion=hoy)
    print(f"  [OK] Deposito exitoso. Saldo actualizado: ${nuevo_saldo:,.2f}")

    # Paso 6: Tres intentos de NIP erróneo y bloqueo de seguridad
    print("\n[Paso 6] Seguridad: 3 intentos erroneos de NIP en cuenta de Carlos:")
    for intento in range(1, 4):
        try:
            cajero.retirar_efectivo("8765-4321", "0000", 500.0, fecha_operacion=hoy)
        except (PinInvalidoError, CuentaBloqueadaError) as e:
            print(f"  Intento {intento}: {e}")

    print(f"  Estado final de cuenta Carlos: {cuenta_carlos.estado.value.upper()}")
    print("\n" + "=" * 60 + "\n  DEMOSTRACION FINALIZADA CON EXITO\n" + "=" * 60)


if __name__ == "__main__":
    ejecutar_demostracion()
