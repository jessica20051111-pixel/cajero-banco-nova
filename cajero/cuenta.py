"""Gestión de cuentas bancarias y credenciales de acceso."""

import os
from dataclasses import dataclass
from enum import Enum
from .excepciones import CuentaBloqueadaError, PinInvalidoError, SaldoInsuficienteError


class EstadoCuenta(str, Enum):
    ACTIVA = "activa"
    BLOQUEADA = "bloqueada"


@dataclass
class Cuenta:
    numero_cuenta: str
    titular: str
    nip: str
    saldo: float
    estado: EstadoCuenta = EstadoCuenta.ACTIVA
    intentos_fallidos: int = 0

    MAX_INTENTOS_NIP: int = 3

    def verificar_nip(self, nip_ingresado: str) -> bool:
        """Verifica el NIP ingresado. Tras 3 intentos fallidos consecutivos, bloquea la cuenta."""
        if self.estado == EstadoCuenta.BLOQUEADA:
            raise CuentaBloqueadaError(
                f"La cuenta {self.numero_cuenta} se encuentra bloqueada por seguridad."
            )

        if nip_ingresado == self.nip:
            self.intentos_fallidos = 0
            return True

        self.intentos_fallidos += 1
        if self.intentos_fallidos >= self.MAX_INTENTOS_NIP:
            self.estado = EstadoCuenta.BLOQUEADA
            raise CuentaBloqueadaError(
                f"Cuenta {self.numero_cuenta} bloqueada tras {self.MAX_INTENTOS_NIP} intentos fallidos."
            )

        intentos_restantes = self.MAX_INTENTOS_NIP - self.intentos_fallidos
        raise PinInvalidoError(
            f"NIP incorrecto. Quedan {intentos_restantes} intento(s) antes del bloqueo."
        )

    def descontar_saldo(self, monto: float) -> None:
        """Descuenta el saldo si hay fondos suficientes (no se permite sobregiro)."""
        if self.estado == EstadoCuenta.BLOQUEADA:
            raise CuentaBloqueadaError(f"La cuenta {self.numero_cuenta} está bloqueada.")

        if monto <= 0:
            raise ValueError("El monto a descontar debe ser positivo.")

        if monto > self.saldo:
            raise SaldoInsuficienteError(
                f"Saldo insuficiente. Saldo actual: ${self.saldo:.2f}, solicitado: ${monto:.2f}."
            )

        self.saldo -= monto

    def abonar_saldo(self, monto: float) -> None:
        """Abona saldo a la cuenta."""
        if self.estado == EstadoCuenta.BLOQUEADA:
            raise CuentaBloqueadaError(f"La cuenta {self.numero_cuenta} está bloqueada.")

        if monto <= 0:
            raise ValueError("El monto a abonar debe ser positivo.")

        self.saldo += monto
