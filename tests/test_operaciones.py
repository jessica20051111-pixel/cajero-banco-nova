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
    # RN-02: Solo múltiplos de 100 pesos
    with pytest.raises(MontoInvalidoError, match="múltiplos de"):
        cajero.retirar_efectivo("5555-4444", "1122", 250.0)


def test_retiro_excede_limite_por_operacion_rechazado(cajero):
    # RN-03: Máximo 5,000 por operación
    with pytest.raises(LimiteOperacionExcedidoError, match="límite por transacción"):
        cajero.retirar_efectivo("5555-4444", "1122", 5100.0)


def test_retiro_excede_limite_diario_acumulado(cajero):
    # RN-04: Límite diario acumulado de 8,000 pesos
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
    # RN-05: Sin sobregiro
    cajero.cuentas["5555-4444"].saldo = 400.0
    with pytest.raises(SaldoInsuficienteError):
        cajero.retirar_efectivo("5555-4444", "1122", 500.0)


def test_deposito_exitoso(cajero):
    # RN-08/RN-09: Depósito válido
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


# --- Pruebas adicionales (RN-05, RN-10, RNF-02 y robustez de montos) ---

def test_retiro_cuenta_bloqueada_rechazado(cajero):
    # RN-10: una cuenta bloqueada no puede retirar
    cajero.cuentas["5555-4444"].estado = EstadoCuenta.BLOQUEADA
    with pytest.raises(CuentaBloqueadaError):
        cajero.retirar_efectivo("5555-4444", "1122", 500.0)
    assert cajero.cuentas["5555-4444"].saldo == 15000.0


def test_deposito_cuenta_bloqueada_rechazado(cajero):
    # RN-10: una cuenta bloqueada no recibe depósitos
    cajero.cuentas["5555-4444"].estado = EstadoCuenta.BLOQUEADA
    with pytest.raises(CuentaBloqueadaError):
        cajero.depositar_efectivo("5555-4444", 500.0)
    assert cajero.cuentas["5555-4444"].saldo == 15000.0


def test_nip_correcto_reinicia_intentos_en_retiro(cajero):
    # RN-07: el NIP correcto reinicia el contador de intentos fallidos
    cuenta = cajero.cuentas["5555-4444"]
    with pytest.raises(Exception):
        cajero.retirar_efectivo("5555-4444", "0000", 500.0)
    assert cuenta.intentos_fallidos == 1
    cajero.retirar_efectivo("5555-4444", "1122", 500.0)
    assert cuenta.intentos_fallidos == 0


def test_tres_nip_erroneos_bloquean_cuenta_en_retiro(cajero):
    # RN-06: tres NIP incorrectos consecutivos bloquean la cuenta
    for _ in range(3):
        with pytest.raises(Exception):
            cajero.retirar_efectivo("5555-4444", "0000", 500.0)
    assert cajero.cuentas["5555-4444"].estado == EstadoCuenta.BLOQUEADA


def test_retiro_rechazado_no_modifica_estado(cajero):
    # RNF-02: un rechazo no altera saldo, efectivo del cajero ni total del día
    hoy = date.today()
    with pytest.raises(LimiteOperacionExcedidoError):
        cajero.retirar_efectivo("5555-4444", "1122", 6000.0, fecha_operacion=hoy)
    assert cajero.cuentas["5555-4444"].saldo == 15000.0
    assert cajero.saldo_cajero == 40000.0
    assert cajero.obtener_total_retirado_hoy("5555-4444", hoy) == 0.0
    assert cajero.transacciones == []


@pytest.mark.parametrize("monto", [float("nan"), float("inf"), -float("inf"), 150.5, -100.0, 0.0])
def test_retiro_montos_invalidos_rechazados(cajero, monto):
    with pytest.raises(MontoInvalidoError):
        cajero.retirar_efectivo("5555-4444", "1122", monto)
    assert cajero.cuentas["5555-4444"].saldo == 15000.0


@pytest.mark.parametrize(
    "monto, esperado",
    [(100, {100: 1}), (300, {200: 1, 100: 1}), (600, {500: 1, 100: 1}), (900, {500: 1, 200: 2}), (5000, {500: 10})],
)
def test_desglose_usa_menor_numero_de_billetes(cajero, monto, esperado):
    assert cajero.calcular_dispensacion_billetes(monto) == esperado


def test_retiro_mayor_al_efectivo_del_cajero_rechazado():
    c = CajeroAutomatico(saldo_cajero=300.0)
    c.registrar_cuenta(Cuenta("1111-0000", "Test", "1234", 5000.0))
    with pytest.raises(MontoInvalidoError, match="no cuenta con suficiente efectivo"):
        c.retirar_efectivo("1111-0000", "1234", 500.0)
    assert c.cuentas["1111-0000"].saldo == 5000.0


def test_deposito_actualiza_efectivo_y_registra_transaccion(cajero):
    cajero.depositar_efectivo("5555-4444", 1000.0)
    assert cajero.saldo_cajero == 41000.0
    assert cajero.transacciones[-1].tipo == "deposito"
