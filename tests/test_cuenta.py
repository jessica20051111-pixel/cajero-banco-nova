"""Pruebas unitarias para la clase Cuenta."""

import pytest
from cajero import Cuenta, EstadoCuenta, PinInvalidoError, CuentaBloqueadaError, SaldoInsuficienteError


def test_cuenta_creacion_exitosa():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 5000.0)
    assert cuenta.numero_cuenta == "1111-2222"
    assert cuenta.titular == "Ana Torres"
    assert cuenta.saldo == 5000.0
    assert cuenta.estado == EstadoCuenta.ACTIVA
    assert cuenta.intentos_fallidos == 0


def test_verificar_nip_correcto_resetea_intentos():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 5000.0)
    # 1 intento fallido
    with pytest.raises(PinInvalidoError):
        cuenta.verificar_nip("9999")
    assert cuenta.intentos_fallidos == 1

    # NIP correcto limpia los intentos fallidos
    assert cuenta.verificar_nip("1234") is True
    assert cuenta.intentos_fallidos == 0


def test_cuenta_bloqueada_tras_tres_intentos_fallidos():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 5000.0)
    with pytest.raises(PinInvalidoError):
        cuenta.verificar_nip("0001")
    with pytest.raises(PinInvalidoError):
        cuenta.verificar_nip("0002")

    # El 3er intento levanta CuentaBloqueadaError y cambia su estado
    with pytest.raises(CuentaBloqueadaError):
        cuenta.verificar_nip("0003")

    assert cuenta.estado == EstadoCuenta.BLOQUEADA
    assert cuenta.intentos_fallidos == 3

    # Intentos posteriores en cuenta bloqueada siguen arrojando CuentaBloqueadaError
    with pytest.raises(CuentaBloqueadaError):
        cuenta.verificar_nip("1234")


def test_descontar_saldo_valido():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 3000.0)
    cuenta.descontar_saldo(1200.0)
    assert cuenta.saldo == 1800.0


def test_descontar_saldo_insuficiente_falla():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 500.0)
    with pytest.raises(SaldoInsuficienteError):
        cuenta.descontar_saldo(600.0)
    assert cuenta.saldo == 500.0


def test_descontar_saldo_monto_negativo_falla():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 500.0)
    with pytest.raises(ValueError):
        cuenta.descontar_saldo(-100.0)


def test_abonar_saldo():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 1000.0)
    cuenta.abonar_saldo(500.0)
    assert cuenta.saldo == 1500.0


def test_abonar_cuenta_bloqueada_falla():
    cuenta = Cuenta("1111-2222", "Ana Torres", "1234", 1000.0, estado=EstadoCuenta.BLOQUEADA)
    with pytest.raises(CuentaBloqueadaError):
        cuenta.abonar_saldo(500.0)
