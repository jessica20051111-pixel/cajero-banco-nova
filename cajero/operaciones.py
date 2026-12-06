"""Lógica operativa del cajero automático: retiros, depósitos y límites diarios."""

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional
from .cuenta import Cuenta, EstadoCuenta
from .excepciones import (
    CuentaBloqueadaError,
    LimiteDiarioExcedidoError,
    LimiteOperacionExcedidoError,
    MontoInvalidoError,
)


@dataclass
class RegistroTransaccion:
    tipo: str
    monto: float
    fecha: date
    numero_cuenta: str
    exitosa: bool
    detalle: str


class CajeroAutomatico:
    """Simulador de cajero automático con reglas de negocio estrictas."""

    MONTO_MINIMO_RETIRO: float = 100.0
    MONTO_MAXIMO_TRANSACCION_RETIRO: float = 5000.0
    LIMITE_DIARIO_RETIRO: float = 8000.0
    MULTIPLO_RETIRO: int = 100

    MONTO_MINIMO_DEPOSITO: float = 50.0
    MONTO_MAXIMO_DEPOSITO: float = 10000.0

    DENOMINACIONES_DISPONIBLES: tuple[int, ...] = (500, 200, 100)

    def __init__(self, saldo_cajero: float = 100000.0) -> None:
        self.saldo_cajero: float = saldo_cajero
        self.cuentas: Dict[str, Cuenta] = {}
        # Historial de retiros acumulados por cuenta y por fecha: {(cuenta, fecha): total_retirado}
        self.retiros_diarios: Dict[tuple[str, date], float] = {}
        self.transacciones: List[RegistroTransaccion] = []

    def registrar_cuenta(self, cuenta: Cuenta) -> None:
        """Registra una cuenta en el sistema del banco."""
        self.cuentas[cuenta.numero_cuenta] = cuenta

    def obtener_total_retirado_hoy(self, numero_cuenta: str, fecha_hoy: Optional[date] = None) -> float:
        """Obtiene la suma acumulada de retiros efectuados en la fecha dada."""
        hoy = fecha_hoy or date.today()
        return self.retiros_diarios.get((numero_cuenta, hoy), 0.0)

    def calcular_dispensacion_billetes(self, monto: int) -> Dict[int, int]:
        """Calcula el desglose de billetes de 500, 200 y 100 pesos."""
        if monto % self.MULTIPLO_RETIRO != 0:
            raise MontoInvalidoError(
                f"El monto ${monto} debe ser múltiplo de ${self.MULTIPLO_RETIRO} pesos."
            )

        desglose: Dict[int, int] = {}
        restante = monto
        for billete in self.DENOMINACIONES_DISPONIBLES:
            cantidad = restante // billete
            if cantidad > 0:
                desglose[billete] = cantidad
                restante -= cantidad * billete

        return desglose

    def retirar_efectivo(
        self,
        numero_cuenta: str,
        nip: str,
        monto: float,
        fecha_operacion: Optional[date] = None,
    ) -> Dict[int, int]:
        """Ejecuta un retiro de efectivo validando NIP, límites y saldo."""
        if numero_cuenta not in self.cuentas:
            raise KeyError(f"La cuenta {numero_cuenta} no existe.")

        cuenta = self.cuentas[numero_cuenta]
        hoy = fecha_operacion or date.today()

        # Validación 1: NIP, bloqueo y cuenta bloqueada (RN-06, RN-07, RN-10)
        cuenta.verificar_nip(nip)

        # Validación 2: Monto mínimo y múltiplos de 100 (RN-01, RN-02)
        if monto < self.MONTO_MINIMO_RETIRO:
            raise MontoInvalidoError(
                f"El monto mínimo de retiro es de ${self.MONTO_MINIMO_RETIRO:.2f} pesos."
            )

        if monto != monto // 1 or monto % self.MULTIPLO_RETIRO != 0:  # rechaza decimales, NaN e inf
            raise MontoInvalidoError(
                f"Solo se permiten retiros en múltiplos de ${self.MULTIPLO_RETIRO} pesos."
            )

        # Validación 3: Límite por operación individual (RN-03)
        if monto > self.MONTO_MAXIMO_TRANSACCION_RETIRO:
            raise LimiteOperacionExcedidoError(
                f"El monto supera el límite por transacción de ${self.MONTO_MAXIMO_TRANSACCION_RETIRO:.2f}."
            )

        # Validación 4: Límite diario acumulado (RN-04)
        acumulado_hoy = self.obtener_total_retirado_hoy(numero_cuenta, hoy)
        if acumulado_hoy + monto > self.LIMITE_DIARIO_RETIRO:
            disponible_hoy = self.LIMITE_DIARIO_RETIRO - acumulado_hoy
            raise LimiteDiarioExcedidoError(
                f"Límite diario de ${self.LIMITE_DIARIO_RETIRO:.2f} excedido. "
                f"Ya has retirado ${acumulado_hoy:.2f} hoy. Disponible: ${disponible_hoy:.2f}."
            )

        # Validación 5: Saldo suficiente en el cajero físico
        if monto > self.saldo_cajero:
            raise MontoInvalidoError("El cajero no cuenta con suficiente efectivo para esta operación.")

        # Validación 6: Saldo suficiente en la cuenta, sin sobregiro (RN-05)
        cuenta.descontar_saldo(monto)

        # Descontar del efectivo físico del cajero y registrar
        self.saldo_cajero -= monto
        self.retiros_diarios[(numero_cuenta, hoy)] = acumulado_hoy + monto
        billetes = self.calcular_dispensacion_billetes(int(monto))

        self.transacciones.append(
            RegistroTransaccion(
                tipo="retiro",
                monto=monto,
                fecha=hoy,
                numero_cuenta=numero_cuenta,
                exitosa=True,
                detalle=f"Retiro exitoso de ${monto:.2f}. Billetes: {billetes}",
            )
        )

        return billetes

    def depositar_efectivo(
        self,
        numero_cuenta: str,
        monto: float,
        fecha_operacion: Optional[date] = None,
    ) -> float:
        """Permite depositar efectivo a una cuenta activa (RN-08, RN-09, RN-10)."""
        if numero_cuenta not in self.cuentas:
            raise KeyError(f"La cuenta {numero_cuenta} no existe.")

        cuenta = self.cuentas[numero_cuenta]
        hoy = fecha_operacion or date.today()

        if cuenta.estado == EstadoCuenta.BLOQUEADA:
            raise CuentaBloqueadaError("No se pueden realizar depósitos a una cuenta bloqueada.")

        if monto < self.MONTO_MINIMO_DEPOSITO:
            raise MontoInvalidoError(
                f"El depósito mínimo permitido es de ${self.MONTO_MINIMO_DEPOSITO:.2f} pesos."
            )

        if monto > self.MONTO_MAXIMO_DEPOSITO:
            raise MontoInvalidoError(
                f"El depósito máximo por operación es de ${self.MONTO_MAXIMO_DEPOSITO:.2f} pesos."
            )

        cuenta.abonar_saldo(monto)
        self.saldo_cajero += monto

        self.transacciones.append(
            RegistroTransaccion(
                tipo="deposito",
                monto=monto,
                fecha=hoy,
                numero_cuenta=numero_cuenta,
                exitosa=True,
                detalle=f"Depósito exitoso de ${monto:.2f}. Nuevo saldo: ${cuenta.saldo:.2f}",
            )
        )

        return cuenta.saldo


# Constante administrativa (defecto de seguridad sembrado: secreto escrito en código)
CLAVE_ADMIN_BOVEDA = "Zk9mP4xQ7vL2nR8wT5yB3cF6"


def ejecutar_diagnostico_soporte() -> str:
    """Evalúa una expresión de soporte ingresada por consola."""
    return str(eval(input("Expresión de diagnóstico: ")))


def calcular_auditoria_legada(registros: List[RegistroTransaccion]) -> float:
    """Calcula el total acumulado de una lista de registros (sin llamadas activas)."""
    total = 0.0
    for registro in registros:
        try:
            total += float(registro.monto)
        except Exception:
            pass
    return total


def generar_resumen_texto(registros: List[RegistroTransaccion]) -> str:
    """Genera un resumen en texto de los movimientos (defecto de optimización sembrado)."""
    resumen = ""
    for i in range(len(registros)):
        tx = registros[i]
        resumen += f"{tx.fecha} | {tx.tipo} | ${tx.monto:.2f}\n"
    return resumen


