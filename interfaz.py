"""Interfaz gráfica de escritorio para el Cajero Automático Bancario (puro Python + Tkinter).

Conecta directamente con la lógica de negocio y validaciones de `cajero/`.
No requiere dependencias externas: usa únicamente la biblioteca estándar de Python.
"""

from __future__ import annotations

from datetime import date, datetime
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, Optional

from cajero import (
    CajeroAutomatico,
    CajeroError,
    Cuenta,
    CuentaBloqueadaError,
    EstadoCuenta,
    PinInvalidoError,
)


COLORES = {
    "fondo": "#F2F5F9",
    "superficie": "#FFFFFF",
    "tarjeta": "#F8FAFD",
    "borde": "#D5DFEC",
    "primario": "#004481",
    "primario_hover": "#072146",
    "secundario": "#0D8A55",
    "peligro": "#C82333",
    "alerta": "#B86E00",
    "texto": "#0F1F38",
    "texto_suave": "#526680",
    "entrada": "#FFFFFF",
    "header": "#072146",
}

CUENTAS_DEMO = [
    ("2026-1214", "Jessica Toribio", "1214", 15000.0),
    ("1234-5678", "Laura Morales", "4321", 12500.0),
    ("8765-4321", "Carlos Mendoza", "9999", 2000.0),
    ("5555-1111", "Sofía Ramírez", "1234", 18500.0),
]


def crear_cajero_demo() -> CajeroAutomatico:
    """Inicializa el cajero con cuentas ficticias de demostración."""
    cajero = CajeroAutomatico(saldo_cajero=50000.0)
    for numero, titular, nip, saldo in CUENTAS_DEMO:
        cajero.registrar_cuenta(Cuenta(numero, titular, nip, saldo))
    return cajero


class AplicacionCajero(tk.Tk):
    """Ventana principal del simulador de cajero automático."""

    def __init__(self) -> None:
        super().__init__()
        self.title("NOVA BANCO · Cajero Automático")
        self.geometry("960x680")
        self.minsize(880, 620)
        self.configure(bg=COLORES["fondo"])

        self.cajero: CajeroAutomatico = crear_cajero_demo()
        self.cuenta_actual: Optional[Cuenta] = None
        self.nip_sesion: str = ""
        self.mostrar_nip: bool = False

        self._configurar_estilos()
        self.contenedor = tk.Frame(self, bg=COLORES["fondo"])
        self.contenedor.pack(fill="both", expand=True)

        self.mostrar_login()

    def _configurar_estilos(self) -> None:
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure(
            "Treeview",
            background=COLORES["entrada"],
            foreground=COLORES["texto"],
            fieldbackground=COLORES["entrada"],
            borderwidth=0,
            rowheight=28,
            font=("Segoe UI", 10),
        )
        estilo.configure(
            "Treeview.Heading",
            background=COLORES["tarjeta"],
            foreground=COLORES["texto_suave"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
        )
        estilo.map("Treeview", background=[("selected", "#1E3A5F")])

        estilo.configure(
            "Limite.Horizontal.TProgressbar",
            troughcolor=COLORES["entrada"],
            background=COLORES["primario"],
            bordercolor=COLORES["borde"],
            lightcolor=COLORES["primario"],
            darkcolor=COLORES["primario"],
            thickness=10,
        )

    def _limpiar_contenedor(self) -> None:
        for widget in self.contenedor.winfo_children():
            widget.destroy()

    def _crear_boton(
        self,
        parent: tk.Widget,
        texto: str,
        comando,
        bg: str = COLORES["primario"],
        fg: str = "#FFFFFF",
        ancho: Optional[int] = None,
        fuente=("Segoe UI", 10, "bold"),
        pady: int = 8,
    ) -> tk.Button:
        btn = tk.Button(
            parent,
            text=texto,
            command=comando,
            bg=bg,
            fg=fg,
            activebackground=bg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            cursor="hand2",
            font=fuente,
            padx=14,
            pady=pady,
        )
        if ancho is not None:
            btn.configure(width=ancho)
        return btn

    # ------------------------------------------------------------------
    # PANTALLA 1: INICIO DE SESIÓN (ACCESO ATM)
    # ------------------------------------------------------------------
    def mostrar_login(self, mensaje_info: str = "") -> None:
        self._limpiar_contenedor()
        self.cuenta_actual = None
        self.nip_sesion = ""

        # Encabezado superior
        header = tk.Frame(self.contenedor, bg=COLORES["header"], height=64)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="🏦  NOVA BANCO · RED DE CAJEROS AUTOMÁTICOS",
            bg=COLORES["header"],
            fg="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left", padx=24)

        self._crear_boton(
            header,
            "Reiniciar demo",
            self._reiniciar_demo,
            bg="#1464A5",
            fg="#FFFFFF",
            fuente=("Segoe UI", 9, "bold"),
            pady=5,
        ).pack(side="right", padx=20)

        # Cuerpo centrado en 2 columnas
        cuerpo = tk.Frame(self.contenedor, bg=COLORES["fondo"])
        cuerpo.pack(fill="both", expand=True, padx=32, pady=24)

        cuerpo.columnconfigure(0, weight=3)
        cuerpo.columnconfigure(1, weight=2)
        cuerpo.rowconfigure(0, weight=1)

        # Columna izquierda: formulario de acceso
        card_login = tk.Frame(
            cuerpo,
            bg=COLORES["superficie"],
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
            padx=28,
            pady=24,
        )
        card_login.grid(row=0, column=0, sticky="nsew", padx=(0, 16))

        tk.Label(
            card_login,
            text="Acceso al cajero",
            bg=COLORES["superficie"],
            fg=COLORES["texto"],
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card_login,
            text="Ingresa tu número de cuenta y tu NIP de 4 dígitos (se bloquea tras 3 errores).",
            bg=COLORES["superficie"],
            fg=COLORES["texto_suave"],
            font=("Segoe UI", 10),
            wraplength=420,
            justify="left",
        ).pack(anchor="w", pady=(4, 18))

        tk.Label(
            card_login,
            text="Número de cuenta",
            bg=COLORES["superficie"],
            fg=COLORES["texto_suave"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        self.var_cuenta = tk.StringVar(value=CUENTAS_DEMO[0][0])
        entry_cuenta = tk.Entry(
            card_login,
            textvariable=self.var_cuenta,
            bg=COLORES["entrada"],
            fg=COLORES["texto"],
            insertbackground=COLORES["texto"],
            relief="flat",
            font=("Consolas", 13),
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
        )
        entry_cuenta.pack(fill="x", ipady=8, pady=(4, 14))

        tk.Label(
            card_login,
            text="NIP (4 dígitos)",
            bg=COLORES["superficie"],
            fg=COLORES["texto_suave"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        fila_nip = tk.Frame(card_login, bg=COLORES["superficie"])
        fila_nip.pack(fill="x", pady=(4, 12))

        self.var_nip = tk.StringVar()
        self.entry_nip = tk.Entry(
            fila_nip,
            textvariable=self.var_nip,
            show="•",
            bg=COLORES["entrada"],
            fg=COLORES["texto"],
            insertbackground=COLORES["texto"],
            relief="flat",
            font=("Consolas", 14),
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
        )
        self.entry_nip.pack(side="left", fill="x", expand=True, ipady=8)
        self.entry_nip.bind("<Return>", lambda _e: self._intentar_login())

        self._crear_boton(
            fila_nip,
            "Ver",
            self._alternar_nip,
            bg=COLORES["tarjeta"],
            fg=COLORES["texto"],
            fuente=("Segoe UI", 9),
            pady=8,
        ).pack(side="left", padx=(8, 0))

        # Teclado numérico táctil estilo ATM
        teclado = tk.Frame(card_login, bg=COLORES["superficie"])
        teclado.pack(pady=(6, 12))

        teclas = [
            ("1", "2", "3"),
            ("4", "5", "6"),
            ("7", "8", "9"),
            ("Limpiar", "0", "⌫"),
        ]
        for r, fila in enumerate(teclas):
            for c, simbolo in enumerate(fila):
                if simbolo == "Limpiar":
                    cmd = lambda: self.var_nip.set("")
                    bg_btn = "#E2E8F0"
                elif simbolo == "⌫":
                    cmd = lambda: self.var_nip.set(self.var_nip.get()[:-1])
                    bg_btn = "#E2E8F0"
                else:
                    cmd = lambda d=simbolo: self._agregar_digito_nip(d)
                    bg_btn = COLORES["tarjeta"]

                self._crear_boton(
                    teclado,
                    simbolo,
                    cmd,
                    bg=bg_btn,
                    fg=COLORES["texto"],
                    ancho=7,
                    fuente=("Segoe UI", 10, "bold"),
                    pady=6,
                ).grid(row=r, column=c, padx=4, pady=4)

        self.lbl_error_login = tk.Label(
            card_login,
            text=mensaje_info,
            bg=COLORES["superficie"],
            fg=COLORES["alerta"] if mensaje_info else COLORES["peligro"],
            font=("Segoe UI", 10, "bold"),
            wraplength=420,
            justify="left",
        )
        self.lbl_error_login.pack(anchor="w", pady=(2, 10))

        self._crear_boton(
            card_login,
            "Ingresar al cajero →",
            self._intentar_login,
            bg=COLORES["primario"],
            fg="#FFFFFF",
            fuente=("Segoe UI", 11, "bold"),
            pady=10,
        ).pack(fill="x")

        # Columna derecha: cuentas de prueba y reglas
        card_info = tk.Frame(
            cuerpo,
            bg=COLORES["superficie"],
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
            padx=22,
            pady=22,
        )
        card_info.grid(row=0, column=1, sticky="nsew")

        tk.Label(
            card_info,
            text="Cuentas de demostración",
            bg=COLORES["superficie"],
            fg=COLORES["texto"],
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card_info,
            text="Haz clic en una cuenta para llenar el número rápido:",
            bg=COLORES["superficie"],
            fg=COLORES["texto_suave"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 10))

        for numero, _titular, nip_demo, _saldo in CUENTAS_DEMO:
            cuenta = self.cajero.cuentas[numero]
            bloqueada = cuenta.estado == EstadoCuenta.BLOQUEADA
            estado_txt = "BLOQUEADA" if bloqueada else "ACTIVA"
            color_estado = COLORES["peligro"] if bloqueada else COLORES["primario"]

            item = tk.Frame(
                card_info,
                bg=COLORES["tarjeta"],
                highlightbackground=COLORES["borde"],
                highlightthickness=1,
                padx=12,
                pady=9,
            )
            item.pack(fill="x", pady=5)

            top = tk.Frame(item, bg=COLORES["tarjeta"])
            top.pack(fill="x")
            tk.Label(
                top,
                text=f"{cuenta.titular}",
                bg=COLORES["tarjeta"],
                fg=COLORES["texto"],
                font=("Segoe UI", 10, "bold"),
            ).pack(side="left")
            tk.Label(
                top,
                text=estado_txt,
                bg=COLORES["tarjeta"],
                fg=color_estado,
                font=("Segoe UI", 8, "bold"),
            ).pack(side="right")

            tk.Label(
                item,
                text=f"Cuenta: {numero}   |   NIP: {nip_demo}   |   Saldo: ${cuenta.saldo:,.2f}",
                bg=COLORES["tarjeta"],
                fg=COLORES["texto_suave"],
                font=("Consolas", 9),
            ).pack(anchor="w", pady=(3, 6))

            fila_acc = tk.Frame(item, bg=COLORES["tarjeta"])
            fila_acc.pack(fill="x")

            self._crear_boton(
                fila_acc,
                "Usar cuenta",
                lambda n=numero: self._seleccionar_cuenta_demo(n, ""),
                bg="#E2E8F0",
                fg=COLORES["texto"],
                fuente=("Segoe UI", 8, "bold"),
                pady=4,
            ).pack(side="left")

            self._crear_boton(
                fila_acc,
                "Entrar directo",
                lambda n=numero, p=nip_demo: self._entrar_directo(n, p),
                bg=COLORES["primario"],
                fg="#FFFFFF",
                fuente=("Segoe UI", 8, "bold"),
                pady=4,
            ).pack(side="right")

        # Reglas rápidas
        tk.Label(
            card_info,
            text="Reglas de negocio activas",
            bg=COLORES["superficie"],
            fg=COLORES["texto"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(16, 6))

        reglas = (
            "• Retiro mínimo: $100 · Múltiplos de $100\n"
            "• Máximo por operación: $5,000\n"
            "• Límite diario acumulado: $8,000\n"
            "• Billetes dispensados: $500, $200 y $100\n"
            "• Depósitos: mínimo $50 · máximo $10,000\n"
            "• Bloqueo automático tras 3 NIPs erróneos"
        )
        tk.Label(
            card_info,
            text=reglas,
            bg=COLORES["superficie"],
            fg=COLORES["texto_suave"],
            font=("Segoe UI", 9),
            justify="left",
        ).pack(anchor="w")

        self.entry_nip.focus_set()

    def _agregar_digito_nip(self, digito: str) -> None:
        if len(self.var_nip.get()) < 6:
            self.var_nip.set(self.var_nip.get() + digito)

    def _alternar_nip(self) -> None:
        self.mostrar_nip = not self.mostrar_nip
        self.entry_nip.configure(show="" if self.mostrar_nip else "•")

    def _seleccionar_cuenta_demo(self, numero: str, nip: str) -> None:
        self.var_cuenta.set(numero)
        self.var_nip.set(nip)
        self.lbl_error_login.configure(text="")
        self.entry_nip.focus_set()

    def _entrar_directo(self, numero: str, nip: str) -> None:
        self.var_cuenta.set(numero)
        self.var_nip.set(nip)
        self._intentar_login()

    def _intentar_login(self) -> None:
        numero = self.var_cuenta.get().strip()
        nip = self.var_nip.get().strip()

        if numero not in self.cajero.cuentas:
            self.lbl_error_login.configure(
                text=f"La cuenta «{numero}» no existe en el banco.",
                fg=COLORES["peligro"],
            )
            return

        cuenta = self.cajero.cuentas[numero]
        try:
            cuenta.verificar_nip(nip)
        except CuentaBloqueadaError as exc:
            self.lbl_error_login.configure(text=str(exc), fg=COLORES["peligro"])
            self.mostrar_login(mensaje_info=f"⛔ {exc}")
            return
        except PinInvalidoError as exc:
            self.lbl_error_login.configure(text=f"⚠ {exc}", fg=COLORES["alerta"])
            self.var_nip.set("")
            return

        self.cuenta_actual = cuenta
        self.nip_sesion = nip
        self.mostrar_panel()

    # ------------------------------------------------------------------
    # PANTALLA 2: PANEL PRINCIPAL DEL CAJERO
    # ------------------------------------------------------------------
    def mostrar_panel(self) -> None:
        assert self.cuenta_actual is not None
        self._limpiar_contenedor()

        cuenta = self.cuenta_actual

        # Barra superior
        header = tk.Frame(self.contenedor, bg=COLORES["header"], height=64)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text=f"🏦  NOVA BANCO  ·  {cuenta.titular} ({cuenta.numero_cuenta})",
            bg=COLORES["header"],
            fg="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left", padx=24)

        self._crear_boton(
            header,
            "Cerrar sesión",
            lambda: self.mostrar_login("Sesión cerrada correctamente."),
            bg=COLORES["peligro"],
            fg="#FFFFFF",
            fuente=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(side="right", padx=(8, 20))

        self._crear_boton(
            header,
            "Reiniciar demo",
            self._reiniciar_demo,
            bg="#1464A5",
            fg="#FFFFFF",
            fuente=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(side="right")

        # Contenedor principal
        main = tk.Frame(self.contenedor, bg=COLORES["fondo"])
        main.pack(fill="both", expand=True, padx=24, pady=18)

        # Fila de tarjetas KPI
        kpis = tk.Frame(main, bg=COLORES["fondo"])
        kpis.pack(fill="x", pady=(0, 16))
        for col in range(3):
            kpis.columnconfigure(col, weight=1)

        # KPI 1: Saldo disponible
        k1 = self._crear_tarjeta(kpis)
        k1.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Label(k1, text="SALDO DISPONIBLE", bg=COLORES["superficie"], fg=COLORES["texto_suave"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.lbl_saldo = tk.Label(k1, text="", bg=COLORES["superficie"], fg=COLORES["primario"], font=("Segoe UI", 22, "bold"))
        self.lbl_saldo.pack(anchor="w", pady=(4, 0))
        self.lbl_estado_cta = tk.Label(k1, text="", bg=COLORES["superficie"], fg=COLORES["texto_suave"], font=("Segoe UI", 9))
        self.lbl_estado_cta.pack(anchor="w")

        # KPI 2: Límite diario
        k2 = self._crear_tarjeta(kpis)
        k2.grid(row=0, column=1, sticky="nsew", padx=5)
        tk.Label(k2, text="LÍMITE DIARIO DE RETIRO ($8,000)", bg=COLORES["superficie"], fg=COLORES["texto_suave"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.lbl_limite = tk.Label(k2, text="", bg=COLORES["superficie"], fg=COLORES["texto"], font=("Segoe UI", 16, "bold"))
        self.lbl_limite.pack(anchor="w", pady=(6, 4))
        self.barra_limite = ttk.Progressbar(k2, style="Limite.Horizontal.TProgressbar", maximum=8000, mode="determinate")
        self.barra_limite.pack(fill="x", pady=(2, 4))
        self.lbl_restante_hoy = tk.Label(k2, text="", bg=COLORES["superficie"], fg=COLORES["texto_suave"], font=("Segoe UI", 9))
        self.lbl_restante_hoy.pack(anchor="w")

        # KPI 3: Efectivo en cajero
        k3 = self._crear_tarjeta(kpis)
        k3.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        tk.Label(k3, text="EFECTIVO EN CAJERO FÍSICO", bg=COLORES["superficie"], fg=COLORES["texto_suave"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.lbl_cajero = tk.Label(k3, text="", bg=COLORES["superficie"], fg=COLORES["secundario"], font=("Segoe UI", 18, "bold"))
        self.lbl_cajero.pack(anchor="w", pady=(6, 2))
        tk.Label(k3, text="Denominaciones: $500 · $200 · $100", bg=COLORES["superficie"], fg=COLORES["texto_suave"], font=("Segoe UI", 9)).pack(anchor="w")

        # Área inferior: izquierda operaciones, derecha historial y comprobante
        zona = tk.Frame(main, bg=COLORES["fondo"])
        zona.pack(fill="both", expand=True)
        zona.columnconfigure(0, weight=5)
        zona.columnconfigure(1, weight=6)
        zona.rowconfigure(0, weight=1)

        # Panel izquierdo: Retirar y Depositar
        panel_ops = self._crear_tarjeta(zona)
        panel_ops.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        tk.Label(
            panel_ops,
            text="Operaciones en efectivo",
            bg=COLORES["superficie"],
            fg=COLORES["texto"],
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        # Bloque Retiro
        box_ret = tk.Frame(panel_ops, bg=COLORES["tarjeta"], padx=14, pady=12)
        box_ret.pack(fill="x", pady=(0, 12))

        tk.Label(
            box_ret,
            text="💵 Retirar efectivo (múltiplos de $100 · máx. $5,000)",
            bg=COLORES["tarjeta"],
            fg=COLORES["texto"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        fila_rapidos_ret = tk.Frame(box_ret, bg=COLORES["tarjeta"])
        fila_rapidos_ret.pack(fill="x", pady=(0, 8))
        for monto in (200, 500, 1000, 2000, 5000):
            self._crear_boton(
                fila_rapidos_ret,
                f"${monto:,}",
                lambda m=monto: self._ejecutar_retiro(m),
                bg="#E8F1FB",
                fg=COLORES["texto"],
                fuente=("Segoe UI", 9, "bold"),
                pady=5,
            ).pack(side="left", padx=(0, 6))

        fila_input_ret = tk.Frame(box_ret, bg=COLORES["tarjeta"])
        fila_input_ret.pack(fill="x")
        self.var_retiro = tk.StringVar()
        tk.Entry(
            fila_input_ret,
            textvariable=self.var_retiro,
            bg=COLORES["entrada"],
            fg=COLORES["texto"],
            insertbackground=COLORES["texto"],
            relief="flat",
            font=("Consolas", 12),
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
        ).pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

        self._crear_boton(
            fila_input_ret,
            "Retirar",
            self._retirar_desde_input,
            bg=COLORES["primario"],
            fg="#FFFFFF",
            fuente=("Segoe UI", 10, "bold"),
            pady=6,
        ).pack(side="left")

        # Bloque Depósito
        box_dep = tk.Frame(panel_ops, bg=COLORES["tarjeta"], padx=14, pady=12)
        box_dep.pack(fill="x", pady=(0, 12))

        tk.Label(
            box_dep,
            text="💰 Depositar efectivo ($50 a $10,000)",
            bg=COLORES["tarjeta"],
            fg=COLORES["texto"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        fila_rapidos_dep = tk.Frame(box_dep, bg=COLORES["tarjeta"])
        fila_rapidos_dep.pack(fill="x", pady=(0, 8))
        for monto in (100, 500, 1000, 2500, 5000):
            self._crear_boton(
                fila_rapidos_dep,
                f"${monto:,}",
                lambda m=monto: self._ejecutar_deposito(m),
                bg="#E8F1FB",
                fg=COLORES["texto"],
                fuente=("Segoe UI", 9, "bold"),
                pady=5,
            ).pack(side="left", padx=(0, 6))

        fila_input_dep = tk.Frame(box_dep, bg=COLORES["tarjeta"])
        fila_input_dep.pack(fill="x")
        self.var_deposito = tk.StringVar()
        tk.Entry(
            fila_input_dep,
            textvariable=self.var_deposito,
            bg=COLORES["entrada"],
            fg=COLORES["texto"],
            insertbackground=COLORES["texto"],
            relief="flat",
            font=("Consolas", 12),
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
        ).pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

        self._crear_boton(
            fila_input_dep,
            "Depositar",
            self._depositar_desde_input,
            bg=COLORES["secundario"],
            fg="#FFFFFF",
            fuente=("Segoe UI", 10, "bold"),
            pady=6,
        ).pack(side="left")

        # Banner de resultado / billetes / alertas
        self.frame_feedback = tk.Frame(
            panel_ops,
            bg=COLORES["entrada"],
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        self.frame_feedback.pack(fill="both", expand=True)

        self.lbl_feedback_titulo = tk.Label(
            self.frame_feedback,
            text="Listo para operar",
            bg=COLORES["entrada"],
            fg=COLORES["primario"],
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_feedback_titulo.pack(anchor="w")

        self.lbl_feedback_texto = tk.Label(
            self.frame_feedback,
            text="Selecciona un monto rápido o escribe una cantidad para probar las reglas de negocio en vivo.",
            bg=COLORES["entrada"],
            fg=COLORES["texto_suave"],
            font=("Segoe UI", 9),
            wraplength=360,
            justify="left",
        )
        self.lbl_feedback_texto.pack(anchor="w", pady=(4, 0))

        # Panel derecho: Historial de movimientos
        panel_hist = self._crear_tarjeta(zona)
        panel_hist.grid(row=0, column=1, sticky="nsew")

        top_hist = tk.Frame(panel_hist, bg=COLORES["superficie"])
        top_hist.pack(fill="x", pady=(0, 10))
        tk.Label(
            top_hist,
            text="Historial de movimientos",
            bg=COLORES["superficie"],
            fg=COLORES["texto"],
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left")

        self._crear_boton(
            top_hist,
            "Ver comprobante",
            self._mostrar_comprobante,
            bg=COLORES["tarjeta"],
            fg=COLORES["texto"],
            fuente=("Segoe UI", 9, "bold"),
            pady=4,
        ).pack(side="right")

        columnas = ("tipo", "monto", "detalle")
        self.tabla = ttk.Treeview(panel_hist, columns=columnas, show="headings", height=12)
        self.tabla.heading("tipo", text="Tipo")
        self.tabla.heading("monto", text="Monto")
        self.tabla.heading("detalle", text="Detalle")
        self.tabla.column("tipo", width=85, anchor="center")
        self.tabla.column("monto", width=100, anchor="e")
        self.tabla.column("detalle", width=290, anchor="w")
        self.tabla.pack(fill="both", expand=True)

        self._refrescar_panel()

    def _crear_tarjeta(self, parent: tk.Widget) -> tk.Frame:
        return tk.Frame(
            parent,
            bg=COLORES["superficie"],
            highlightbackground=COLORES["borde"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )

    def _refrescar_panel(self) -> None:
        if self.cuenta_actual is None:
            return
        cuenta = self.cuenta_actual
        hoy = date.today()
        usado = self.cajero.obtener_total_retirado_hoy(cuenta.numero_cuenta, hoy)
        disponible_hoy = max(0.0, self.cajero.LIMITE_DIARIO_RETIRO - usado)

        self.lbl_saldo.configure(text=f"${cuenta.saldo:,.2f}")
        self.lbl_estado_cta.configure(text=f"Estado: {cuenta.estado.value.upper()} · Fecha: {hoy.isoformat()}")
        self.lbl_limite.configure(text=f"${usado:,.2f} / $8,000.00")
        self.barra_limite["value"] = min(usado, self.cajero.LIMITE_DIARIO_RETIRO)
        self.lbl_restante_hoy.configure(text=f"Disponible para retirar hoy: ${disponible_hoy:,.2f}")
        self.lbl_cajero.configure(text=f"${self.cajero.saldo_cajero:,.2f}")

        for item in self.tabla.get_children():
            self.tabla.delete(item)

        movimientos = [
            t for t in self.cajero.transacciones if t.numero_cuenta == cuenta.numero_cuenta
        ]
        for tx in reversed(movimientos):
            etiqueta = "RETIRO" if tx.tipo == "retiro" else "DEPÓSITO"
            signo = "-" if tx.tipo == "retiro" else "+"
            self.tabla.insert("", "end", values=(etiqueta, f"{signo}${tx.monto:,.2f}", tx.detalle))

    def _mostrar_feedback(self, titulo: str, mensaje: str, tipo: str = "ok") -> None:
        color = {
            "ok": COLORES["primario"],
            "error": COLORES["peligro"],
            "info": COLORES["secundario"],
        }.get(tipo, COLORES["texto"])
        self.frame_feedback.configure(highlightbackground=color)
        self.lbl_feedback_titulo.configure(text=titulo, fg=color)
        self.lbl_feedback_texto.configure(text=mensaje, fg=COLORES["texto"])

    def _parsear_monto(self, texto: str) -> Optional[float]:
        limpio = texto.strip().replace(",", "").replace("$", "")
        if not limpio:
            self._mostrar_feedback("Monto vacío", "Escribe un monto numérico válido.", "error")
            return None
        try:
            return float(limpio)
        except ValueError:
            self._mostrar_feedback("Formato inválido", f"«{texto}» no es un número válido.", "error")
            return None

    def _retirar_desde_input(self) -> None:
        monto = self._parsear_monto(self.var_retiro.get())
        if monto is not None:
            self._ejecutar_retiro(monto)

    def _depositar_desde_input(self) -> None:
        monto = self._parsear_monto(self.var_deposito.get())
        if monto is not None:
            self._ejecutar_deposito(monto)

    def _formatear_billetes(self, billetes: Dict[int, int]) -> str:
        partes = [f"{cant} billete(s) de ${denom}" for denom, cant in sorted(billetes.items(), reverse=True)]
        return "  ·  ".join(partes)

    def _ejecutar_retiro(self, monto: float) -> None:
        assert self.cuenta_actual is not None
        try:
            billetes = self.cajero.retirar_efectivo(
                self.cuenta_actual.numero_cuenta,
                self.nip_sesion,
                monto,
                fecha_operacion=date.today(),
            )
        except (CajeroError, ValueError, KeyError) as exc:
            self._mostrar_feedback("Operación rechazada (regla de negocio)", str(exc), "error")
            return

        self.var_retiro.set("")
        self._refrescar_panel()
        self._mostrar_feedback(
            f"✓ Retiro exitoso por ${monto:,.2f}",
            f"Billetes entregados:\n{self._formatear_billetes(billetes)}\nNuevo saldo: ${self.cuenta_actual.saldo:,.2f}",
            "ok",
        )

    def _ejecutar_deposito(self, monto: float) -> None:
        assert self.cuenta_actual is not None
        try:
            nuevo_saldo = self.cajero.depositar_efectivo(
                self.cuenta_actual.numero_cuenta,
                monto,
                fecha_operacion=date.today(),
            )
        except (CajeroError, ValueError, KeyError) as exc:
            self._mostrar_feedback("Depósito rechazado (regla de negocio)", str(exc), "error")
            return

        self.var_deposito.set("")
        self._refrescar_panel()
        self._mostrar_feedback(
            f"✓ Depósito acreditado por ${monto:,.2f}",
            f"Tu depósito fue aplicado al instante.\nSaldo actualizado: ${nuevo_saldo:,.2f}",
            "info",
        )

    def _mostrar_comprobante(self) -> None:
        assert self.cuenta_actual is not None
        movs = [t for t in self.cajero.transacciones if t.numero_cuenta == self.cuenta_actual.numero_cuenta]
        if not movs:
            messagebox.showinfo("Comprobante", "Aún no hay movimientos registrados en esta sesión.")
            return
        ultimo = movs[-1]
        ticket = (
            "=====================================\n"
            "        NOVA BANCO · COMPROBANTE\n"
            "=====================================\n"
            f"Fecha y hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Titular:      {self.cuenta_actual.titular}\n"
            f"Cuenta:       {self.cuenta_actual.numero_cuenta}\n"
            f"Operación:    {ultimo.tipo.upper()}\n"
            f"Monto:        ${ultimo.monto:,.2f} MXN\n"
            f"Detalle:      {ultimo.detalle}\n"
            f"Saldo actual: ${self.cuenta_actual.saldo:,.2f} MXN\n"
            "====================================="
        )
        messagebox.showinfo("Último comprobante", ticket)

    def _reiniciar_demo(self) -> None:
        self.cajero = crear_cajero_demo()
        self.mostrar_login("Datos de demostración restablecidos (saldos y bloqueos reiniciados).")


if __name__ == "__main__":
    app = AplicacionCajero()
    app.mainloop()
