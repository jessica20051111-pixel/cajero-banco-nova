"""Pruebas unitarias para CajeroAutomatico y sus reglas de negocio."""

from datetime import date, timedelta
import pytest
from cajero import (
    CajeroAutomatico,
    Cuenta,
    EstadoCuenta,
    CuentaBloqueadaError,
    LimiteDiarioExcedidoError,
    LimiteOperacionExcedidoError,
    MontoInvalidoError,
    SaldoInsuficienteError,
)


@pytest.fixture
def cajero():
    c = CajeroAutomatico(saldo_cajero=40000.0)
    cuenta = Cuenta(
        numero_cuenta="5555-4444",
        titular="Mariana Garza",
        nip="1122",
        saldo=15000.0,
    )
    c.registrar_cuenta(cuenta)
    return c


def test_retiro_exitoso_y_desglose_billetes(cajero):
    hoy = date.today()
    billetes = cajero.retirar_efectivo("5555-4444", "1122", 1800.0, fecha_operacion=hoy)
    assert billetes == {500: 3, 200: 1, 100: 1}
    assert cajero.cuentas["5555-4444"].saldo == 13200.0
    assert cajero.obtener_total_retirado_hoy("5555-4444", hoy) == 1800.0


def test_retiro_monto_menor_al_minimo_rechazado(cajero):
    # RN-01: Mínimo 100 pesos
    with pytest.raises(MontoInvalidoError, match="monto mínimo"):
        cajero.retirar_efectivo("5555-4444", "1122", 50.0)


def test_retiro_monto_no_multiplo_de_cien_rechazado(cajero):
    # RN-01: Múltiplo de 100 pesos
    with pytest.raises(MontoInvalidoError, match="múltiplos de"):
        cajero.retirar_efectivo("5555-4444", "1122", 250.0)


def test_retiro_excede_limite_por_operacion_rechazado(cajero):
    # RN-04: Máximo 5,000 por operación
    with pytest.raises(LimiteOperacionExcedidoError, match="límite por transacción"):
        cajero.retirar_efectivo("5555-4444", "1122", 5100.0)


def test_retiro_excede_limite_diario_acumulado(cajero):
    # RN-02: Límite diario acumulado de 8,000 pesos
    hoy = date.today()
    cajero.retirar_efectivo("5555-4444", "1122", 5000.0, fecha_operacion=hoy)
    cajero.retirar_efectivo("5555-4444", "1122", 2500.0, fecha_operacion=hoy)
    assert cajero.obtener_total_retirado_hoy("5555-4444", hoy) == 7500.0

    # Intentar retirar 1,000 superaría los 8,000 (7,500 + 1,000 = 8,500)
    with pytest.raises(LimiteDiarioExcedidoError, match="Límite diario"):
        cajero.retirar_efectivo("5555-4444", "1122", 1000.0, fecha_operacion=hoy)


def test_limite_diario_se_reinicia_al_siguiente_dia(cajero):
    ayer = date.today() - timedelta(days=1)
    hoy = date.today()
    # Retiró el máximo ayer
    cajero.retirar_efectivo("5555-4444", "1122", 5000.0, fecha_operacion=ayer)
    cajero.retirar_efectivo("5555-4444", "1122", 3000.0, fecha_operacion=ayer)
    assert cajero.obtener_total_retirado_hoy("5555-4444", ayer) == 8000.0

    # Hoy tiene nuevamente disponibles sus 8,000
    billetes = cajero.retirar_efectivo("5555-4444", "1122", 4000.0, fecha_operacion=hoy)
    assert billetes == {500: 8}
    assert cajero.obtener_total_retirado_hoy("5555-4444", hoy) == 4000.0


def test_retiro_saldo_insuficiente(cajero):
    # RN-03: Saldo suficiente
    cajero.cuentas["5555-4444"].saldo = 400.0
    with pytest.raises(SaldoInsuficienteError):
        cajero.retirar_efectivo("5555-4444", "1122", 500.0)


def test_deposito_exitoso(cajero):
    # RN-06: Depósito válido
    saldo_nuevo = cajero.depositar_efectivo("5555-4444", 2500.0)
    assert saldo_nuevo == 17500.0


def test_deposito_menor_al_minimo_falla(cajero):
    with pytest.raises(MontoInvalidoError, match="mínimo permitido"):
        cajero.depositar_efectivo("5555-4444", 20.0)


def test_deposito_mayor_al_maximo_falla(cajero):
    with pytest.raises(MontoInvalidoError, match="máximo por operación"):
        cajero.depositar_efectivo("5555-4444", 15000.0)


def test_operacion_cuenta_inexistente_falla(cajero):
    with pytest.raises(KeyError):
        cajero.retirar_efectivo("9999-9999", "0000", 500.0)
