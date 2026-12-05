"""Excepciones de dominio para el cajero automático bancario."""


class CajeroError(Exception):
    """Excepción base para operaciones del cajero automático."""


class PinInvalidoError(CajeroError):
    """Se ingresó un NIP incorrecto."""


class CuentaBloqueadaError(CajeroError):
    """La cuenta o tarjeta se encuentra bloqueada por intentos fallidos o administrativa."""


class SaldoInsuficienteError(CajeroError):
    """El saldo disponible en la cuenta es insuficiente para completar el retiro."""


class MontoInvalidoError(CajeroError):
    """El monto solicitado no cumple las denominaciones mínimas o múltiplos válidos."""


class LimiteDiarioExcedidoError(CajeroError):
    """El monto solicitado supera el límite acumulado permitido por día."""


class LimiteOperacionExcedidoError(CajeroError):
    """El monto supera el tope permitido para una sola transacción."""
