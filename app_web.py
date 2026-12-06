"""NOVA BANCO · Aplicación Web de Cajero Automático y Banca Digital (puro Python).

Servidor local sin dependencias externas (`http.server` + `json`) conectado directamente
a la lógica de negocio real de `cajero/` (`CajeroAutomatico`, `Cuenta` y excepciones).

Ejecución:
    python app_web.py
Abrir en navegador:
    http://localhost:8000
"""

from __future__ import annotations

from datetime import date, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
import random
import threading
from typing import Any, Dict, List

from cajero import (
    CajeroAutomatico,
    CajeroError,
    Cuenta,
    CuentaBloqueadaError,
    PinInvalidoError,
)


CUENTAS_DEMO = [
    ("2026-1214", "Jessica Toribio", "1214", 15000.0, "4555 •••• •••• 1214", "Débito Preferente"),
    ("1234-5678", "Laura Morales", "4321", 12500.0, "4555 •••• •••• 5678", "Débito Nómina"),
    ("8765-4321", "Carlos Mendoza", "9999", 2000.0, "4555 •••• •••• 4321", "Débito Clásica"),
    ("5555-1111", "Sofía Ramírez", "1234", 18500.0, "4555 •••• •••• 1111", "Débito Clásica"),
]

META_CUENTAS = {
    num: {"tarjeta": tarjeta, "producto": prod, "nip_demo": nip}
    for num, _tit, nip, _sal, tarjeta, prod in CUENTAS_DEMO
}

def _nuevo_cajero() -> CajeroAutomatico:
    cajero = CajeroAutomatico(saldo_cajero=50000.0)
    for numero, titular, nip, saldo, _tarjeta, _prod in CUENTAS_DEMO:
        cajero.registrar_cuenta(Cuenta(numero, titular, nip, saldo))
    return cajero


_LOCK = threading.Lock()
_CAJERO: CajeroAutomatico = _nuevo_cajero()
_FOLIOS: Dict[int, Dict[str, Any]] = {}


def _generar_folio() -> str:
    return f"NB-{datetime.now().strftime('%Y%m%d')}-{random.randint(100000, 999999)}"


def _resumen_cuentas() -> List[Dict[str, Any]]:
    hoy = date.today()
    salida = []
    for numero, _titular, nip_demo, _saldo, tarjeta, producto in CUENTAS_DEMO:
        cta = _CAJERO.cuentas[numero]
        usado = _CAJERO.obtener_total_retirado_hoy(numero, hoy)
        salida.append(
            {
                "numero_cuenta": cta.numero_cuenta,
                "titular": cta.titular,
                "tarjeta": tarjeta,
                "producto": producto,
                "nip_demo": nip_demo,
                "saldo": cta.saldo,
                "estado": cta.estado.value,
                "intentos_fallidos": cta.intentos_fallidos,
                "retirado_hoy": usado,
                "disponible_hoy": max(0.0, _CAJERO.LIMITE_DIARIO_RETIRO - usado),
            }
        )
    return salida


def _estado_cuenta(numero_cuenta: str) -> Dict[str, Any]:
    hoy = date.today()
    cta = _CAJERO.cuentas[numero_cuenta]
    usado = _CAJERO.obtener_total_retirado_hoy(numero_cuenta, hoy)
    meta = META_CUENTAS.get(numero_cuenta, {"tarjeta": "4555 •••• •••• 0000", "producto": "Débito"})

    movs = []
    for idx, tx in enumerate(_CAJERO.transacciones):
        if tx.numero_cuenta != numero_cuenta:
            continue
        extra = _FOLIOS.get(idx, {})
        movs.append(
            {
                "folio": extra.get("folio", f"NB-{tx.fecha.strftime('%Y%m%d')}-{1000 + idx}"),
                "hora": extra.get("hora", datetime.now().strftime("%H:%M:%S")),
                "tipo": tx.tipo,
                "monto": tx.monto,
                "fecha": tx.fecha.isoformat(),
                "detalle": tx.detalle,
                "billetes": extra.get("billetes"),
                "saldo_posterior": extra.get("saldo_posterior", cta.saldo),
            }
        )
    movs.reverse()

    return {
        "numero_cuenta": cta.numero_cuenta,
        "titular": cta.titular,
        "tarjeta": meta["tarjeta"],
        "producto": meta["producto"],
        "saldo": cta.saldo,
        "estado": cta.estado.value,
        "intentos_fallidos": cta.intentos_fallidos,
        "retirado_hoy": usado,
        "limite_diario": _CAJERO.LIMITE_DIARIO_RETIRO,
        "limite_operacion": _CAJERO.MONTO_MAXIMO_TRANSACCION_RETIRO,
        "disponible_hoy": max(0.0, _CAJERO.LIMITE_DIARIO_RETIRO - usado),
        "saldo_cajero": _CAJERO.saldo_cajero,
        "fecha": hoy.isoformat(),
        "movimientos": movs,
    }


def _parsear_monto(valor: Any) -> float:
    """Convierte el monto recibido por la API a float finito o lanza ValueError en español."""
    if isinstance(valor, bool) or valor is None:
        raise ValueError("Ingresa un monto numérico válido.")
    try:
        monto = float(valor)
    except (TypeError, ValueError):
        raise ValueError("Ingresa un monto numérico válido.") from None
    if not math.isfinite(monto):
        raise ValueError("Ingresa un monto numérico válido.")
    return monto


def _mensaje_error(exc: Exception) -> str:
    """Texto limpio de una excepción (KeyError agrega comillas extra a su mensaje)."""
    if isinstance(exc, KeyError) and exc.args:
        return str(exc.args[0])
    return str(exc)


HTML_APP = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>NOVA BANCO · Banca Digital &amp; Cajero Automático</title>
  <style>
    :root {
      --navy-950: #04152d;
      --navy-900: #072146;
      --navy-800: #0c3166;
      --blue-700: #004481;
      --blue-600: #1464a5;
      --blue-500: #1973b8;
      --aqua: #2dcccd;
      --aqua-soft: #e6f9f9;
      --canvas: #f2f5f9;
      --white: #ffffff;
      --border: #dde5f0;
      --border-strong: #c5d2e3;
      --ink: #0f1f38;
      --ink-2: #475a75;
      --ink-3: #71839c;
      --green: #0d8a55;
      --green-bg: #e8f7f0;
      --red: #c82333;
      --red-bg: #fdecef;
      --amber: #b86e00;
      --amber-bg: #fff5e1;
      --shadow-sm: 0 2px 8px rgba(7, 33, 70, 0.06);
      --shadow-md: 0 10px 28px rgba(7, 33, 70, 0.09);
      --shadow-lg: 0 20px 44px rgba(7, 33, 70, 0.16);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
      background: var(--canvas);
      color: var(--ink);
      min-height: 100vh;
      -webkit-font-smoothing: antialiased;
    }

    /* TOP CORPORATE BAR */
    .topbar {
      background: linear-gradient(90deg, var(--navy-950), var(--navy-900) 55%, var(--blue-700));
      color: #fff;
      height: 66px;
      padding: 0 28px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      box-shadow: 0 4px 16px rgba(4, 21, 45, 0.22);
      position: sticky;
      top: 0;
      z-index: 30;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      font-weight: 800;
      letter-spacing: 0.06em;
      font-size: 1.15rem;
    }
    .brand-mark {
      width: 36px;
      height: 36px;
      border-radius: 9px;
      background: linear-gradient(135deg, var(--aqua), #5eead4);
      display: grid;
      place-items: center;
      color: var(--navy-950);
      font-weight: 900;
      font-size: 1.1rem;
      box-shadow: 0 4px 12px rgba(45, 204, 205, 0.35);
    }
    .brand-sub {
      font-size: 0.72rem;
      font-weight: 500;
      letter-spacing: 0.04em;
      color: rgba(255,255,255,0.72);
      display: block;
      margin-top: -2px;
    }
    .top-meta {
      display: flex;
      align-items: center;
      gap: 16px;
      font-size: 0.82rem;
    }
    .sec-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: rgba(255,255,255,0.1);
      border: 1px solid rgba(255,255,255,0.16);
      padding: 5px 11px;
      border-radius: 999px;
      color: #dff8f8;
      font-size: 0.76rem;
    }
    .dot-live {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #2ee59d;
      box-shadow: 0 0 0 3px rgba(46,229,157,0.25);
    }
    .btn-top {
      background: rgba(255,255,255,0.12);
      color: #fff;
      border: 1px solid rgba(255,255,255,0.22);
      border-radius: 8px;
      padding: 7px 13px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.15s;
    }
    .btn-top:hover { background: rgba(255,255,255,0.22); }
    .btn-top.exit { background: rgba(200,35,51,0.85); border-color: transparent; }
    .btn-top.exit:hover { background: #dc2626; }

    /* LOGIN VIEW */
    .login-hero {
      background: linear-gradient(180deg, var(--navy-900) 0%, var(--navy-900) 210px, var(--canvas) 210px);
      padding: 34px 24px 48px;
      min-height: calc(100vh - 66px);
    }
    .login-wrap {
      max-width: 1080px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: 1.05fr 1fr;
      gap: 28px;
      align-items: start;
    }
    @media (max-width: 900px) {
      .login-wrap { grid-template-columns: 1fr; }
      .sec-pill { display: none; }
    }
    .login-intro { color: #fff; padding-top: 8px; }
    .login-intro h1 { font-size: 2rem; font-weight: 700; line-height: 1.2; margin-bottom: 10px; }
    .login-intro p { color: rgba(255,255,255,0.8); font-size: 0.96rem; line-height: 1.55; margin-bottom: 26px; }

    /* REALISTIC BANK DEBIT CARD */
    .debit-card {
      background: linear-gradient(135deg, #0b2e63 0%, #004e92 48%, #041d42 100%);
      border-radius: 18px;
      padding: 24px 26px;
      color: #fff;
      position: relative;
      overflow: hidden;
      box-shadow: var(--shadow-lg);
      max-width: 410px;
      aspect-ratio: 1.586 / 1;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      border: 1px solid rgba(255,255,255,0.16);
    }
    .debit-card::before {
      content: "";
      position: absolute;
      width: 260px;
      height: 260px;
      border-radius: 50%;
      background: radial-gradient(circle, rgba(45,204,205,0.28), transparent 70%);
      top: -90px;
      right: -70px;
      pointer-events: none;
    }
    .debit-card.blocked {
      background: linear-gradient(135deg, #4b121c 0%, #7f1d1d 55%, #2b0a10 100%);
    }
    .dc-top { display: flex; justify-content: space-between; align-items: center; z-index: 1; }
    .dc-bank { font-weight: 800; letter-spacing: 0.09em; font-size: 0.95rem; }
    .dc-type { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; color: #9becec; font-weight: 700; }
    .dc-chip-row { display: flex; align-items: center; gap: 14px; z-index: 1; margin: 4px 0; }
    .emv-chip {
      width: 46px;
      height: 34px;
      border-radius: 6px;
      background: linear-gradient(135deg, #f3d78a, #c99a32 55%, #f5df9c);
      border: 1px solid rgba(0,0,0,0.25);
      position: relative;
    }
    .emv-chip::after {
      content: "";
      position: absolute;
      inset: 6px 10px;
      border: 1px solid rgba(90,60,10,0.45);
      border-radius: 3px;
    }
    .dc-number {
      font-family: 'Consolas', 'Courier New', monospace;
      font-size: 1.32rem;
      letter-spacing: 0.14em;
      text-shadow: 0 2px 4px rgba(0,0,0,0.35);
      z-index: 1;
    }
    .dc-bottom { display: flex; justify-content: space-between; align-items: flex-end; z-index: 1; }
    .dc-label { font-size: 0.62rem; text-transform: uppercase; letter-spacing: 0.08em; color: rgba(255,255,255,0.68); }
    .dc-holder { font-size: 0.96rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; margin-top: 2px; }
    .dc-circles { display: flex; align-items: center; }
    .dc-circles span { width: 26px; height: 26px; border-radius: 50%; display: inline-block; }
    .dc-circles .c1 { background: #eb001b; opacity: 0.92; }
    .dc-circles .c2 { background: #f79e1b; margin-left: -10px; opacity: 0.88; }

    /* DEMO ACCOUNTS LIST ON LOGIN */
    .demo-strip {
      margin-top: 24px;
      background: var(--white);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
      box-shadow: var(--shadow-sm);
      max-width: 460px;
    }
    .demo-strip h3 { font-size: 0.88rem; color: var(--navy-900); margin-bottom: 10px; text-transform: uppercase; letter-spacing: 0.04em; }
    .acct-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 12px;
      border: 1px solid var(--border);
      border-radius: 10px;
      margin-bottom: 8px;
      cursor: pointer;
      transition: all 0.15s;
      background: #fafcff;
    }
    .acct-row:hover { border-color: var(--blue-500); background: #f0f6ff; }
    .acct-row.active { border-color: var(--blue-700); background: #eaf3fc; box-shadow: 0 0 0 2px rgba(25,115,184,0.14); }
    .acct-name { font-weight: 700; font-size: 0.9rem; color: var(--ink); }
    .acct-sub { font-size: 0.78rem; color: var(--ink-2); font-family: 'Consolas', monospace; margin-top: 2px; }
    .status-tag {
      font-size: 0.68rem;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 999px;
      text-transform: uppercase;
    }
    .status-tag.ok { background: var(--green-bg); color: var(--green); }
    .status-tag.bad { background: var(--red-bg); color: var(--red); }

    /* LOGIN FORM CARD */
    .login-card {
      background: var(--white);
      border-radius: 16px;
      padding: 28px;
      box-shadow: var(--shadow-lg);
      border: 1px solid var(--border);
    }
    .login-card h2 { font-size: 1.35rem; color: var(--navy-900); margin-bottom: 4px; }
    .login-card .sub { font-size: 0.88rem; color: var(--ink-2); margin-bottom: 20px; }
    .field-label {
      display: block;
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--ink-2);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      margin-bottom: 6px;
    }
    .text-input {
      width: 100%;
      padding: 12px 14px;
      border: 1.5px solid var(--border-strong);
      border-radius: 10px;
      font-size: 1rem;
      font-family: 'Consolas', monospace;
      color: var(--ink);
      background: #fff;
      outline: none;
      transition: border-color 0.15s, box-shadow 0.15s;
    }
    .text-input:focus { border-color: var(--blue-500); box-shadow: 0 0 0 3px rgba(25,115,184,0.14); }

    /* PIN OTP DOTS */
    .pin-dots {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
      margin: 8px 0 16px;
    }
    .pin-box {
      height: 52px;
      border: 1.5px solid var(--border-strong);
      border-radius: 10px;
      display: grid;
      place-items: center;
      font-size: 1.55rem;
      font-weight: 800;
      color: var(--navy-900);
      background: #f8fafd;
    }
    .pin-box.filled { border-color: var(--blue-700); background: #eef5fc; }

    /* AUTHENTIC ATM KEYPAD */
    .atm-pad {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 8px;
      margin-bottom: 16px;
    }
    .pad-key {
      height: 46px;
      border: 1px solid var(--border-strong);
      border-radius: 9px;
      background: linear-gradient(180deg, #ffffff, #edf2f8);
      color: var(--navy-900);
      font-size: 1.05rem;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 2px 0 #cbd5e1;
      transition: transform 0.06s;
    }
    .pad-key:active { transform: translateY(1px); box-shadow: none; }
    .pad-key.fn-cancel { background: #dc2626; color: #fff; border-color: #b91c1c; font-size: 0.72rem; box-shadow: 0 2px 0 #991b1b; }
    .pad-key.fn-clear { background: #eab308; color: #1f2937; border-color: #ca8a04; font-size: 0.72rem; box-shadow: 0 2px 0 #a16207; }
    .pad-key.fn-enter { background: #0d8a55; color: #fff; border-color: #096c42; font-size: 0.72rem; box-shadow: 0 2px 0 #065f39; }

    .btn-primary {
      width: 100%;
      padding: 13px 18px;
      border: none;
      border-radius: 10px;
      background: linear-gradient(90deg, var(--blue-700), var(--blue-500));
      color: #fff;
      font-size: 0.96rem;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 6px 16px rgba(0, 68, 129, 0.24);
      transition: filter 0.15s;
    }
    .btn-primary:hover { filter: brightness(1.08); }
    .btn-outline {
      padding: 9px 14px;
      border: 1.5px solid var(--border-strong);
      border-radius: 9px;
      background: #fff;
      color: var(--navy-900);
      font-weight: 600;
      font-size: 0.85rem;
      cursor: pointer;
    }
    .btn-outline:hover { border-color: var(--blue-500); color: var(--blue-700); background: #f3f8fe; }

    .banner {
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: 10px;
      font-size: 0.88rem;
      line-height: 1.45;
      border-left: 4px solid;
    }
    .banner.error { background: var(--red-bg); color: #841421; border-color: var(--red); }
    .banner.ok { background: var(--green-bg); color: #075936; border-color: var(--green); }
    .banner.info { background: #eaf3fc; color: var(--navy-900); border-color: var(--blue-500); }

    /* DASHBOARD SHELL */
    .shell {
      max-width: 1260px;
      margin: 24px auto;
      padding: 0 22px 48px;
      display: grid;
      grid-template-columns: 270px 1fr;
      gap: 24px;
      align-items: start;
    }
    @media (max-width: 960px) { .shell { grid-template-columns: 1fr; } }

    .sidebar {
      background: var(--white);
      border-radius: 16px;
      border: 1px solid var(--border);
      padding: 18px;
      box-shadow: var(--shadow-sm);
    }
    .mini-card {
      background: linear-gradient(135deg, var(--navy-900), var(--blue-700));
      color: #fff;
      border-radius: 12px;
      padding: 15px;
      margin-bottom: 16px;
    }
    .mini-card .mc-name { font-weight: 700; font-size: 0.95rem; }
    .mini-card .mc-num { font-family: 'Consolas', monospace; font-size: 0.8rem; color: #9becec; margin-top: 3px; }
    .mini-card .mc-prod { font-size: 0.72rem; color: rgba(255,255,255,0.75); margin-top: 8px; display: flex; justify-content: space-between; }

    .nav-btn {
      width: 100%;
      display: flex;
      align-items: center;
      gap: 11px;
      padding: 11px 13px;
      border: none;
      background: transparent;
      color: var(--ink-2);
      font-size: 0.9rem;
      font-weight: 600;
      border-radius: 10px;
      cursor: pointer;
      text-align: left;
      margin-bottom: 4px;
      transition: all 0.14s;
    }
    .nav-btn:hover { background: #f2f6fb; color: var(--navy-900); }
    .nav-btn.active { background: #e8f1fb; color: var(--blue-700); font-weight: 700; }

    /* MAIN CONTENT CARDS */
    .account-hero {
      background: linear-gradient(125deg, var(--navy-900) 0%, var(--blue-700) 65%, #166cb2 100%);
      color: #fff;
      border-radius: 16px;
      padding: 24px 28px;
      display: grid;
      grid-template-columns: 1.3fr 1fr;
      gap: 20px;
      align-items: center;
      box-shadow: var(--shadow-md);
      margin-bottom: 20px;
    }
    @media (max-width: 720px) { .account-hero { grid-template-columns: 1fr; } }
    .hero-eyebrow { font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.08em; color: #9becec; font-weight: 700; }
    .hero-balance-row { display: flex; align-items: center; gap: 12px; margin: 6px 0; }
    .hero-balance { font-size: 2.35rem; font-weight: 800; letter-spacing: -0.02em; }
    .eye-btn {
      background: rgba(255,255,255,0.14);
      border: none;
      color: #fff;
      border-radius: 8px;
      padding: 6px 9px;
      cursor: pointer;
      font-size: 0.82rem;
    }
    .hero-sub { font-size: 0.84rem; color: rgba(255,255,255,0.8); }
    .limit-widget {
      background: rgba(255,255,255,0.1);
      border: 1px solid rgba(255,255,255,0.16);
      border-radius: 12px;
      padding: 15px 17px;
    }
    .limit-top { display: flex; justify-content: space-between; font-size: 0.8rem; color: rgba(255,255,255,0.85); margin-bottom: 8px; }
    .prog-track { height: 9px; background: rgba(0,0,0,0.28); border-radius: 999px; overflow: hidden; }
    .prog-bar { height: 100%; background: linear-gradient(90deg, var(--aqua), #6ee7b7); transition: width 0.35s ease; }
    .limit-foot { display: flex; justify-content: space-between; font-size: 0.78rem; color: rgba(255,255,255,0.8); margin-top: 8px; }

    .surface-card {
      background: var(--white);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 22px 24px;
      box-shadow: var(--shadow-sm);
      margin-bottom: 20px;
    }
    .surface-card h2 { font-size: 1.12rem; color: var(--navy-900); margin-bottom: 4px; }
    .surface-card .desc { font-size: 0.86rem; color: var(--ink-2); margin-bottom: 16px; }

    .ops-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
    @media (max-width: 780px) { .ops-grid { grid-template-columns: 1fr; } }

    .quick-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 14px; }
    .quick-amt {
      padding: 11px 8px;
      border: 1.5px solid var(--border);
      border-radius: 10px;
      background: #f8fafd;
      color: var(--navy-900);
      font-weight: 700;
      font-size: 0.92rem;
      cursor: pointer;
      transition: all 0.14s;
    }
    .quick-amt:hover { border-color: var(--blue-500); background: #eaf3fc; color: var(--blue-700); }
    .inline-form { display: flex; gap: 10px; }

    /* MEXICAN BANKNOTES DISPENSER */
    .dispenser-box {
      margin-top: 16px;
      background: #f7fafd;
      border: 1.5px solid var(--border);
      border-radius: 14px;
      padding: 16px;
    }
    .bills-rack { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 12px; }
    .banknote {
      min-width: 155px;
      border-radius: 10px;
      padding: 11px 14px;
      color: #fff;
      position: relative;
      overflow: hidden;
      box-shadow: 0 6px 14px rgba(0,0,0,0.14);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .banknote.b500 { background: linear-gradient(135deg, #1b4d89, #2b6cb0); }
    .banknote.b200 { background: linear-gradient(135deg, #1e6b45, #2f855a); }
    .banknote.b100 { background: linear-gradient(135deg, #9b2226, #c53030); }
    .bn-denom { font-size: 1.2rem; font-weight: 800; font-family: 'Consolas', monospace; }
    .bn-sub { font-size: 0.65rem; text-transform: uppercase; letter-spacing: 0.06em; opacity: 0.88; }
    .bn-qty {
      background: rgba(255,255,255,0.22);
      border-radius: 8px;
      padding: 4px 10px;
      font-weight: 800;
      font-size: 0.95rem;
    }

    /* STATEMENT TABLE */
    .filter-row { display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; }
    .chip-filter {
      padding: 6px 13px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      background: #fff;
      color: var(--ink-2);
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
    }
    .chip-filter.active { background: var(--navy-900); color: #fff; border-color: var(--navy-900); }

    table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
    th {
      text-align: left;
      font-size: 0.74rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--ink-3);
      padding: 10px 10px;
      border-bottom: 2px solid var(--border);
    }
    td { padding: 12px 10px; border-bottom: 1px solid var(--border); vertical-align: middle; }
    tr:hover td { background: #f8fbff; }
    .tx-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-weight: 700;
      font-size: 0.78rem;
      padding: 4px 10px;
      border-radius: 999px;
    }
    .tx-badge.retiro { background: var(--red-bg); color: var(--red); }
    .tx-badge.deposito { background: var(--green-bg); color: var(--green); }
    .tx-amt { font-family: 'Consolas', monospace; font-weight: 800; font-size: 0.95rem; }
    .tx-amt.retiro { color: var(--red); }
    .tx-amt.deposito { color: var(--green); }

    /* RULES & DOC */
    .rules-cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; margin-bottom: 18px; }
    @media (max-width: 720px) { .rules-cards { grid-template-columns: 1fr; } }
    .rule-item {
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
      background: #fafcff;
    }
    .rule-item h4 { font-size: 0.9rem; color: var(--navy-900); margin-bottom: 4px; }
    .rule-item p { font-size: 0.83rem; color: var(--ink-2); line-height: 1.45; }
    .rule-group { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-3); font-weight: 800; margin: 6px 0 10px; }
    .rule-item .rn {
      display: inline-block;
      font-family: 'Consolas', monospace;
      font-size: 0.7rem;
      font-weight: 800;
      color: var(--blue-700);
      background: #e3effa;
      border-radius: 6px;
      padding: 2px 7px;
      margin-right: 6px;
      vertical-align: 1px;
    }

    /* MODAL RECEIPT */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(4, 21, 45, 0.58);
      display: grid;
      place-items: center;
      z-index: 50;
      padding: 20px;
    }
    .receipt-paper {
      background: #fff;
      width: 100%;
      max-width: 400px;
      border-radius: 14px;
      padding: 24px;
      box-shadow: var(--shadow-lg);
      border-top: 6px solid var(--navy-900);
    }
    .rc-head { text-align: center; border-bottom: 1px dashed var(--border-strong); padding-bottom: 14px; margin-bottom: 14px; }
    .rc-row { display: flex; justify-content: space-between; gap: 14px; font-size: 0.86rem; padding: 6px 0; border-bottom: 1px solid #f1f5f9; }
    .rc-row span:first-child { color: var(--ink-2); }
    .rc-row span:last-child { font-weight: 700; color: var(--ink); font-family: 'Consolas', monospace; text-align: right; }
    .rc-status { text-align: center; font-size: 0.78rem; font-weight: 800; letter-spacing: 0.08em; color: var(--green); background: var(--green-bg); border-radius: 8px; padding: 6px; margin-bottom: 10px; }
    .rc-total { border-top: 1px dashed var(--border-strong); margin-top: 8px; padding-top: 10px; border-bottom: none; font-size: 1rem; }
    .rc-foot { text-align: center; font-size: 0.72rem; color: var(--ink-3); margin-top: 14px; line-height: 1.5; }

    /* TOAST */
    .toast-wrap { position: fixed; bottom: 22px; right: 22px; z-index: 60; display: flex; flex-direction: column; gap: 8px; pointer-events: none; }
    @media (max-width: 720px) {
      .toast-wrap { left: 16px; right: 16px; bottom: 16px; }
      .toast { max-width: none; }
      .topbar { padding: 0 14px; height: 60px; }
      .brand { font-size: 0.92rem; gap: 9px; }
      .brand-name { white-space: nowrap; }
      .brand-sub { display: none; }
      .top-meta { gap: 8px; }
      .btn-top { padding: 6px 9px; font-size: 0.72rem; white-space: nowrap; }
    }
    .toast {
      background: var(--navy-900);
      color: #fff;
      padding: 12px 16px;
      border-radius: 10px;
      font-size: 0.86rem;
      font-weight: 600;
      box-shadow: var(--shadow-md);
      border-left: 4px solid var(--aqua);
      max-width: 340px;
    }
    .toast.err { border-left-color: #f87171; }
    .toast.ok { border-left-color: #34d399; }

    .hidden { display: none !important; }
    @media print {
      @page { margin: 12mm; }
      /* Solo se imprime el comprobante: todo lo demás se oculta */
      body > *:not(#modalReceipt) { display: none !important; }
      body { background: #fff; }
      #modalReceipt { position: static; display: block; background: #fff; padding: 0; }
      .receipt-paper { box-shadow: none; border: 1px solid #999; border-top: 6px solid #072146; max-width: 380px; margin: 0 auto; }
      .no-print { display: none !important; }
      * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="brand-mark">N</div>
      <div>
        <span class="brand-name">NOVA BANCO</span>
        <span class="brand-sub">Banca Digital &amp; Red de Cajeros · Suc. Reforma #0412</span>
      </div>
    </div>
    <div class="top-meta">
      <span class="sec-pill"><span class="dot-live"></span> Conexión segura · <span id="relojVivo"></span></span>
      <button class="btn-top" onclick="reiniciarDemo()">Reiniciar demo</button>
      <button id="btnSalirTop" class="btn-top exit hidden" onclick="cerrarSesion()">Cerrar sesión</button>
    </div>
  </header>

  <div id="toastWrap" class="toast-wrap"></div>

  <!-- PANTALLA DE INICIO DE SESIÓN -->
  <section id="viewLogin" class="login-hero">
    <div class="login-wrap">
      <div>
        <div class="login-intro">
          <h1>Bienvenido a tu Cajero Automático</h1>
          <p>Realiza retiros con dispensación de billetes, depósitos en efectivo y consulta de movimientos con validación de seguridad bancaria en tiempo real.</p>
        </div>

        <!-- TARJETA DE DÉBITO VISUAL -->
        <div id="previewCard" class="debit-card">
          <div class="dc-top">
            <span class="dc-bank">NOVA BANCO</span>
            <span id="dcProd" class="dc-type">Débito Preferente</span>
          </div>
          <div class="dc-chip-row">
            <div class="emv-chip"></div>
            <span style="font-size:0.8rem; opacity:0.8;">))) Contactless</span>
          </div>
          <div id="dcNum" class="dc-number">4555 •••• •••• 1214</div>
          <div class="dc-bottom">
            <div>
              <div class="dc-label">Titular</div>
              <div id="dcHolder" class="dc-holder">JESSICA TORIBIO</div>
            </div>
            <div class="dc-circles"><span class="c1"></span><span class="c2"></span></div>
          </div>
        </div>

        <!-- CUENTAS DE DEMOSTRACIÓN -->
        <div class="demo-strip">
          <h3>Tarjetas disponibles para demostración</h3>
          <p style="font-size:0.76rem; color:var(--ink-3); margin:-4px 0 10px;">Solo para esta demo se muestra el NIP; en un cajero real nunca se muestra.</p>
          <div id="listaCuentasDemo"></div>
        </div>
      </div>

      <!-- FORMULARIO DE ACCESO + TECLADO ATM -->
      <div class="login-card">
        <h2>Ingresa tu tarjeta y NIP</h2>
        <p class="sub">Tu cuenta se bloquea automáticamente tras 3 intentos fallidos consecutivos de NIP.</p>

        <label class="field-label" for="inpCuenta">Número de cuenta</label>
        <input id="inpCuenta" class="text-input" value="2026-1214" placeholder="Ej. 2026-1214" oninput="actualizarTarjetaPreview()" />

        <label class="field-label" style="margin-top:16px;">NIP de 4 dígitos</label>
        <input id="inpNip" type="password" maxlength="4" class="hidden" />
        <div class="pin-dots" onclick="document.getElementById('inpNipVis').focus()">
          <div id="dot0" class="pin-box"></div>
          <div id="dot1" class="pin-box"></div>
          <div id="dot2" class="pin-box"></div>
          <div id="dot3" class="pin-box"></div>
        </div>
        <input id="inpNipVis" type="password" maxlength="4" class="text-input" style="margin-bottom:14px;" placeholder="Escribe tu NIP o usa el teclado del cajero" oninput="syncNip(this.value)" onkeydown="if(event.key==='Enter') iniciarSesion()" />

        <div class="atm-pad">
          <button class="pad-key" onclick="addNip('1')">1</button>
          <button class="pad-key" onclick="addNip('2')">2</button>
          <button class="pad-key" onclick="addNip('3')">3</button>
          <button class="pad-key fn-cancel" onclick="clearNip()">CANCELAR</button>

          <button class="pad-key" onclick="addNip('4')">4</button>
          <button class="pad-key" onclick="addNip('5')">5</button>
          <button class="pad-key" onclick="addNip('6')">6</button>
          <button class="pad-key fn-clear" onclick="backNip()">CORREGIR</button>

          <button class="pad-key" onclick="addNip('7')">7</button>
          <button class="pad-key" onclick="addNip('8')">8</button>
          <button class="pad-key" onclick="addNip('9')">9</button>
          <button class="pad-key fn-enter" onclick="iniciarSesion()">ENTRAR</button>

          <button class="pad-key" onclick="clearNip()">C</button>
          <button class="pad-key" onclick="addNip('0')">0</button>
          <button class="pad-key" onclick="entrarRapidoActual()">Demo</button>
          <button class="pad-key" style="font-size:0.76rem;" onclick="toggleMostrarNip()">Ver</button>
        </div>

        <button class="btn-primary" onclick="iniciarSesion()">Acceder a mi cuenta</button>
        <div id="loginBanner" class="banner hidden"></div>
      </div>
    </div>
  </section>

  <!-- PANEL PRINCIPAL BANCARIO -->
  <section id="viewDash" class="shell hidden">
    <aside class="sidebar">
      <div class="mini-card">
        <div id="sbName" class="mc-name">Laura Morales</div>
        <div id="sbCard" class="mc-num">4555 •••• •••• 5678</div>
        <div class="mc-prod">
          <span id="sbProd">Débito Nómina</span>
          <span>ACTIVA</span>
        </div>
      </div>

      <button id="nav-resumen" class="nav-btn active" onclick="cambiarTab('resumen')">🏦 Resumen y Operaciones</button>
      <button id="nav-movs" class="nav-btn" onclick="cambiarTab('movs')">📄 Estado de Cuenta</button>
      <button id="nav-reglas" class="nav-btn" onclick="cambiarTab('reglas')">📘 Reglas y límites</button>
      <hr style="border:none; border-top:1px solid var(--border); margin:12px 0;" />
      <button class="nav-btn" onclick="abrirUltimoComprobante()">🧾 Comprobante</button>
      <button class="nav-btn" style="color:var(--red);" onclick="cerrarSesion()">🚪 Retirar tarjeta / Salir</button>
    </aside>

    <div>
      <!-- HERO DE CUENTA -->
      <div class="account-hero">
        <div>
          <div id="heroEyebrow" class="hero-eyebrow">Cuenta de Débito · 1234-5678</div>
          <div class="hero-balance-row">
            <div id="heroSaldo" class="hero-balance">$12,500.00</div>
            <button class="eye-btn" onclick="toggleSaldo()" title="Ocultar o mostrar saldo">👁</button>
          </div>
          <div id="heroSub" class="hero-sub">Saldo disponible MXN · Efectivo en cajero: $50,000.00</div>
        </div>
        <div class="limit-widget">
          <div class="limit-top">
            <span>Límite diario de retiro</span>
            <strong id="heroLimTxt">$0.00 / $8,000.00</strong>
          </div>
          <div class="prog-track"><div id="heroProg" class="prog-bar" style="width:0%"></div></div>
          <div class="limit-foot">
            <span id="heroDispHoy">Disponible hoy: $8,000.00</span>
            <span>Máx. $5,000 / op.</span>
          </div>
        </div>
      </div>

      <!-- TAB 1: RESUMEN Y OPERACIONES -->
      <div id="tab-resumen">
        <div class="ops-grid">
          <!-- RETIRO -->
          <div class="surface-card">
            <h2>Retiro de efectivo</h2>
            <p class="desc">Mínimo $100 · Múltiplos de $100 · Máximo $5,000 por transacción.</p>
            <div class="quick-grid">
              <button class="quick-amt" onclick="retirar(200)">$200</button>
              <button class="quick-amt" onclick="retirar(500)">$500</button>
              <button class="quick-amt" onclick="retirar(1000)">$1,000</button>
              <button class="quick-amt" onclick="retirar(1700)">$1,700</button>
              <button class="quick-amt" onclick="retirar(2000)">$2,000</button>
              <button class="quick-amt" onclick="retirar(5000)">$5,000</button>
            </div>
            <div class="inline-form">
              <input id="inpRetiro" type="number" step="50" class="text-input" placeholder="Otro monto (ej. 1300)" />
              <button class="btn-primary" style="width:auto; white-space:nowrap;" onclick="retirar(document.getElementById('inpRetiro').value)">Retirar</button>
            </div>
          </div>

          <!-- DEPÓSITO -->
          <div class="surface-card">
            <h2>Depósito en efectivo</h2>
            <p class="desc">Abono inmediato a tu cuenta activa · Mínimo $50 · Máximo $10,000.</p>
            <div class="quick-grid">
              <button class="quick-amt" onclick="depositar(100)">$100</button>
              <button class="quick-amt" onclick="depositar(500)">$500</button>
              <button class="quick-amt" onclick="depositar(1000)">$1,000</button>
              <button class="quick-amt" onclick="depositar(2500)">$2,500</button>
              <button class="quick-amt" onclick="depositar(5000)">$5,000</button>
              <button class="quick-amt" onclick="depositar(10000)">$10,000</button>
            </div>
            <div class="inline-form">
              <input id="inpDeposito" type="number" step="50" class="text-input" placeholder="Otro monto (ej. 750)" />
              <button class="btn-primary" style="width:auto; white-space:nowrap; background:linear-gradient(90deg,#0d8a55,#10b981);" onclick="depositar(document.getElementById('inpDeposito').value)">Depositar</button>
            </div>
          </div>
        </div>

        <!-- DISPENSADOR / FEEDBACK DE ÚLTIMA OPERACIÓN -->
        <div id="opResultCard" class="surface-card">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
            <div>
              <h2 id="opResTitle">Dispensador y estado de operación</h2>
              <p id="opResMsg" class="desc" style="margin-bottom:0;">Selecciona un retiro o depósito para ver el desglose de billetes o las validaciones de reglas de negocio en tiempo real.</p>
            </div>
            <button id="btnVerTicketRapido" class="btn-outline hidden" onclick="abrirUltimoComprobante()">Ver comprobante</button>
          </div>
          <div id="dispenserVisual" class="dispenser-box hidden">
            <strong style="font-size:0.86rem; color:var(--navy-900);">💵 Efectivo dispensado por el cajero:</strong>
            <div id="billsRack" class="bills-rack"></div>
          </div>
        </div>

        <!-- ÚLTIMOS MOVIMIENTOS RESUMEN -->
        <div class="surface-card">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
            <h2 style="margin:0;">Movimientos recientes</h2>
            <button class="btn-outline" onclick="cambiarTab('movs')">Ver estado de cuenta completo</button>
          </div>
          <table>
            <thead><tr><th>Folio / Hora</th><th>Tipo</th><th>Detalle</th><th style="text-align:right;">Monto</th></tr></thead>
            <tbody id="tbodyRecientes"></tbody>
          </table>
        </div>
      </div>

      <!-- TAB 2: ESTADO DE CUENTA COMPLETO -->
      <div id="tab-movs" class="hidden">
        <div class="surface-card">
          <h2>Estado de cuenta de la sesión</h2>
          <p class="desc">Historial completo de retiros y depósitos realizados hoy en tu cuenta.</p>
          <div class="filter-row">
            <button id="flt-todos" class="chip-filter active" onclick="filtrarMovs('todos')">Todos</button>
            <button id="flt-retiro" class="chip-filter" onclick="filtrarMovs('retiro')">Solo retiros</button>
            <button id="flt-deposito" class="chip-filter" onclick="filtrarMovs('deposito')">Solo depósitos</button>
          </div>
          <table>
            <thead><tr><th>Folio</th><th>Fecha y hora</th><th>Operación</th><th>Detalle</th><th style="text-align:right;">Monto</th><th>Comprobante</th></tr></thead>
            <tbody id="tbodyTodos"></tbody>
          </table>
        </div>
      </div>

      <!-- TAB 3: REGLAS Y LÍMITES -->
      <div id="tab-reglas" class="hidden">
        <div class="surface-card">
          <h2>Reglas y límites vigentes</h2>
          <p class="desc">Condiciones de operación del cajero automático NOVA BANCO.</p>

          <div class="rule-group">Retiros de efectivo</div>
          <div class="rules-cards">
            <div class="rule-item"><h4><span class="rn">RN-01</span>Monto mínimo</h4><p>El retiro mínimo es de $100 MXN.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-02</span>Billetes disponibles</h4><p>Solo múltiplos de $100: el cajero entrega billetes de $500, $200 y $100.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-03</span>Máximo por operación</h4><p>Hasta $5,000 en un solo retiro.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-04</span>Límite diario</h4><p>Hasta $8,000 acumulados por día calendario en la misma cuenta.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-05</span>Sin sobregiro</h4><p>Si tu saldo es menor al monto solicitado, el retiro se cancela.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-11</span>Retiros por día</h4><p>Máximo 3 retiros de efectivo por día calendario en cada cuenta.</p></div>
          </div>

          <div class="rule-group">Seguridad</div>
          <div class="rules-cards">
            <div class="rule-item"><h4><span class="rn">RN-06</span>Bloqueo por NIP</h4><p>Con 3 NIP incorrectos consecutivos, la cuenta se bloquea de forma preventiva.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-07</span>Contador de intentos</h4><p>Al ingresar el NIP correcto, el contador de intentos fallidos vuelve a cero.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-10</span>Cuenta bloqueada</h4><p>Una cuenta bloqueada no puede realizar retiros ni recibir depósitos.</p></div>
          </div>

          <div class="rule-group">Depósitos en efectivo</div>
          <div class="rules-cards" style="margin-bottom:0;">
            <div class="rule-item"><h4><span class="rn">RN-08</span>Depósito mínimo</h4><p>El depósito mínimo es de $50 MXN.</p></div>
            <div class="rule-item"><h4><span class="rn">RN-09</span>Depósito máximo</h4><p>Hasta $10,000 en efectivo por operación.</p></div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- MODAL DE COMPROBANTE BANCARIO IMPRIMIBLE -->
  <div id="modalReceipt" class="modal-backdrop hidden" onclick="if(event.target===this) cerrarComprobante()">
    <div class="receipt-paper">
      <div class="rc-head">
        <div style="font-weight:900; letter-spacing:0.08em; color:var(--navy-900); font-size:1.1rem;">NOVA BANCO</div>
        <div style="font-size:0.76rem; color:var(--ink-2); margin-top:2px;">COMPROBANTE DE OPERACIÓN EN CAJERO</div>
        <div style="font-size:0.72rem; color:var(--ink-3);">Sucursal Reforma #0412 · CDMX</div>
      </div>
      <div id="rcBody"></div>
      <div class="rc-foot">Conserva este comprobante.<br>Para aclaraciones presenta el folio de la operación.</div>
      <div class="no-print" style="display:flex; gap:10px; margin-top:18px;">
        <button class="btn-primary" onclick="window.print()">🖨 Imprimir / Guardar PDF</button>
        <button class="btn-outline" onclick="cerrarComprobante()">Cerrar</button>
      </div>
    </div>
  </div>

  <script>
    let cuentasCache = [];
    let sesion = { cuenta: null, nip: null, datos: null };
    let ocultarSaldo = false;
    let filtroMov = 'todos';

    const fmt = (n) => '$' + Number(n).toLocaleString('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    function actualizarReloj() {
      const ahora = new Date();
      document.getElementById('relojVivo').textContent = ahora.toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }
    setInterval(actualizarReloj, 1000);
    actualizarReloj();

    function toast(texto, tipo = 'ok') {
      const wrap = document.getElementById('toastWrap');
      const div = document.createElement('div');
      div.className = 'toast ' + tipo;
      div.textContent = texto;
      wrap.appendChild(div);
      while (wrap.children.length > 3) wrap.firstChild.remove();
      setTimeout(() => div.remove(), 3800);
    }

    const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    async function api(url, body = null) {
      const opts = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {};
      try {
        const res = await fetch(url, opts);
        const data = await res.json();
        return { ok: res.ok, data };
      } catch (e) {
        return { ok: false, data: { error: 'No fue posible comunicarse con el cajero. Intenta de nuevo.' } };
      }
    }

    function syncNip(val) {
      const limpio = val.replace(/\D/g, '').slice(0, 4);
      document.getElementById('inpNip').value = limpio;
      document.getElementById('inpNipVis').value = limpio;
      const mostrar = document.getElementById('inpNipVis').type === 'text';
      for (let i = 0; i < 4; i++) {
        const box = document.getElementById('dot' + i);
        if (i < limpio.length) {
          box.textContent = mostrar ? limpio[i] : '●';
          box.classList.add('filled');
        } else {
          box.textContent = '';
          box.classList.remove('filled');
        }
      }
    }
    function addNip(d) { syncNip(document.getElementById('inpNip').value + d); }
    function clearNip() { syncNip(''); }
    function backNip() { syncNip(document.getElementById('inpNip').value.slice(0, -1)); }
    function toggleMostrarNip() {
      const el = document.getElementById('inpNipVis');
      el.type = el.type === 'password' ? 'text' : 'password';
      syncNip(el.value);
    }

    function actualizarTarjetaPreview() {
      const num = document.getElementById('inpCuenta').value.trim();
      const found = cuentasCache.find(c => c.numero_cuenta === num);
      const card = document.getElementById('previewCard');
      if (found) {
        document.getElementById('dcHolder').textContent = found.titular.toUpperCase();
        document.getElementById('dcNum').textContent = found.tarjeta;
        document.getElementById('dcProd').textContent = found.producto + (found.estado === 'bloqueada' ? ' · BLOQUEADA' : '');
        card.classList.toggle('blocked', found.estado === 'bloqueada');
      } else {
        document.getElementById('dcHolder').textContent = 'CLIENTE NOVA BANCO';
        document.getElementById('dcNum').textContent = '4555 •••• •••• ' + (num.slice(-4) || '0000');
        document.getElementById('dcProd').textContent = 'Débito';
        card.classList.remove('blocked');
      }
      document.querySelectorAll('.acct-row').forEach(r => r.classList.toggle('active', r.dataset.num === num));
    }

    async function cargarCuentasDemo() {
      const { data } = await api('/api/cuentas');
      cuentasCache = data.cuentas;
      const cont = document.getElementById('listaCuentasDemo');
      const actual = document.getElementById('inpCuenta').value.trim();
      cont.innerHTML = cuentasCache.map(c => `
        <div class="acct-row ${c.numero_cuenta === actual ? 'active' : ''}" data-num="${esc(c.numero_cuenta)}" onclick="seleccionarCuenta('${esc(c.numero_cuenta)}')">
          <div>
            <div class="acct-name">${esc(c.titular)}</div>
            <div class="acct-sub">Cuenta ${esc(c.numero_cuenta)} · NIP ${esc(c.nip_demo)} · ${fmt(c.saldo)}</div>
          </div>
          <span class="status-tag ${c.estado === 'activa' ? 'ok' : 'bad'}">${esc(c.estado)}</span>
        </div>
      `).join('');
      actualizarTarjetaPreview();
    }

    function seleccionarCuenta(num) {
      document.getElementById('inpCuenta').value = num;
      clearNip();
      document.getElementById('loginBanner').classList.add('hidden');
      actualizarTarjetaPreview();
      document.getElementById('inpNipVis').focus();
    }

    function entrarRapidoActual() {
      const num = document.getElementById('inpCuenta').value.trim();
      const found = cuentasCache.find(c => c.numero_cuenta === num);
      if (found) {
        syncNip(found.nip_demo);
        iniciarSesion();
      }
    }

    function setLoginBanner(msg, tipo = 'error') {
      const b = document.getElementById('loginBanner');
      b.textContent = msg;
      b.className = 'banner ' + tipo;
    }

    async function iniciarSesion() {
      const numero_cuenta = document.getElementById('inpCuenta').value.trim();
      const nip = document.getElementById('inpNip').value.trim();
      if (!numero_cuenta) {
        setLoginBanner('Ingresa tu número de cuenta.', 'error');
        return;
      }
      if (!/^\d{4}$/.test(nip)) {
        setLoginBanner('El NIP debe tener 4 dígitos.', 'error');
        toast('El NIP debe tener 4 dígitos.', 'err');
        return;
      }
      const { ok, data } = await api('/api/login', { numero_cuenta, nip });
      if (!ok) {
        setLoginBanner(data.error, 'error');
        toast(data.error, 'err');
        clearNip();
        await cargarCuentasDemo();
        return;
      }
      sesion = { cuenta: numero_cuenta, nip, datos: data.cuenta };
      document.getElementById('loginBanner').classList.add('hidden');
      document.getElementById('viewLogin').classList.add('hidden');
      document.getElementById('viewDash').classList.remove('hidden');
      document.getElementById('btnSalirTop').classList.remove('hidden');
      document.getElementById('dispenserVisual').classList.add('hidden');
      document.getElementById('opResTitle').textContent = 'Dispensador y estado de operación';
      document.getElementById('opResMsg').textContent = 'Selecciona un retiro o depósito para operar en tiempo real.';
      cambiarTab('resumen');
      renderDash(data.cuenta);
      toast(`Bienvenido(a), ${data.cuenta.titular}`, 'ok');
    }

    function cambiarTab(tab) {
      ['resumen', 'movs', 'reglas'].forEach(t => {
        document.getElementById('tab-' + t).classList.toggle('hidden', t !== tab);
        document.getElementById('nav-' + t).classList.toggle('active', t === tab);
      });
    }

    function toggleSaldo() {
      ocultarSaldo = !ocultarSaldo;
      if (sesion.datos) renderDash(sesion.datos);
    }

    function filtrarMovs(f) {
      filtroMov = f;
      ['todos', 'retiro', 'deposito'].forEach(id => document.getElementById('flt-' + id).classList.toggle('active', id === f));
      if (sesion.datos) renderTablas(sesion.datos);
    }

    function renderDash(c) {
      sesion.datos = c;
      document.getElementById('sbName').textContent = c.titular;
      document.getElementById('sbCard').textContent = c.tarjeta;
      document.getElementById('sbProd').textContent = c.producto;
      document.getElementById('heroEyebrow').textContent = `${c.producto} · Cuenta ${c.numero_cuenta}`;
      document.getElementById('heroSaldo').textContent = ocultarSaldo ? '••••••••' : fmt(c.saldo);
      document.getElementById('heroSub').textContent = `Saldo disponible MXN · Efectivo en cajero #0412: ${fmt(c.saldo_cajero)}`;
      document.getElementById('heroLimTxt').textContent = `${fmt(c.retirado_hoy)} / ${fmt(c.limite_diario)}`;
      document.getElementById('heroProg').style.width = Math.min(100, (c.retirado_hoy / c.limite_diario) * 100) + '%';
      document.getElementById('heroDispHoy').textContent = `Disponible hoy: ${fmt(c.disponible_hoy)}`;
      document.getElementById('btnVerTicketRapido').classList.toggle('hidden', !c.movimientos.length);
      renderTablas(c);
    }

    function renderTablas(c) {
      const rec = document.getElementById('tbodyRecientes');
      const recientes = c.movimientos.slice(0, 5);
      if (!recientes.length) {
        rec.innerHTML = '<tr><td colspan="4" style="color:var(--ink-3); text-align:center; padding:22px;">Aún no realizas operaciones en esta sesión.</td></tr>';
      } else {
        rec.innerHTML = recientes.map(m => `
          <tr>
            <td><strong>${esc(m.folio)}</strong><br><span style="font-size:0.76rem; color:var(--ink-3);">${esc(m.hora)}</span></td>
            <td><span class="tx-badge ${m.tipo}">${m.tipo === 'retiro' ? '↗ Retiro' : '↙ Depósito'}</span></td>
            <td style="color:var(--ink-2);">${esc(m.detalle)}</td>
            <td style="text-align:right;" class="tx-amt ${m.tipo}">${m.tipo === 'retiro' ? '-' : '+'}${fmt(m.monto)}</td>
          </tr>
        `).join('');
      }

      const todos = document.getElementById('tbodyTodos');
      const filtrados = filtroMov === 'todos' ? c.movimientos : c.movimientos.filter(m => m.tipo === filtroMov);
      if (!filtrados.length) {
        todos.innerHTML = '<tr><td colspan="6" style="color:var(--ink-3); text-align:center; padding:24px;">No hay movimientos con este filtro.</td></tr>';
      } else {
        todos.innerHTML = filtrados.map((m, i) => `
          <tr>
            <td><strong>${esc(m.folio)}</strong></td>
            <td>${esc(m.fecha)} · ${esc(m.hora)}</td>
            <td><span class="tx-badge ${m.tipo}">${m.tipo === 'retiro' ? '↗ Retiro' : '↙ Depósito'}</span></td>
            <td style="color:var(--ink-2);">${esc(m.detalle)}</td>
            <td style="text-align:right;" class="tx-amt ${m.tipo}">${m.tipo === 'retiro' ? '-' : '+'}${fmt(m.monto)}</td>
            <td><button class="btn-outline" style="padding:5px 10px; font-size:0.76rem;" onclick="abrirComprobantePorFolio('${esc(m.folio)}')">Ver ticket</button></td>
          </tr>
        `).join('');
      }
    }

    async function retirar(montoRaw) {
      const monto = Number(montoRaw);
      if (!montoRaw || Number.isNaN(monto)) {
        toast('Ingresa un monto numérico válido.', 'err');
        return;
      }
      const { ok, data } = await api('/api/retirar', {
        numero_cuenta: sesion.cuenta,
        nip: sesion.nip,
        monto,
      });
      if (!ok) {
        document.getElementById('opResTitle').textContent = '⛔ Retiro rechazado por regla bancaria';
        document.getElementById('opResMsg').textContent = data.error;
        document.getElementById('dispenserVisual').classList.add('hidden');
        toast(data.error, 'err');
        return;
      }
      document.getElementById('inpRetiro').value = '';
      renderDash(data.cuenta);
      document.getElementById('opResTitle').textContent = `✓ Retiro autorizado por ${fmt(monto)} · Folio ${data.folio}`;
      document.getElementById('opResMsg').textContent = `Nuevo saldo disponible: ${fmt(data.cuenta.saldo)}. Retira tus billetes y tu comprobante.`;
      const rack = document.getElementById('billsRack');
      rack.innerHTML = Object.entries(data.billetes)
        .sort((a, b) => Number(b[0]) - Number(a[0]))
        .map(([denom, cant]) => `
          <div class="banknote b${denom}">
            <div>
              <div class="bn-denom">$${denom}</div>
              <div class="bn-sub">Pesos MXN</div>
            </div>
            <div class="bn-qty">× ${cant}</div>
          </div>
        `).join('');
      document.getElementById('dispenserVisual').classList.remove('hidden');
      toast(`Retiro exitoso de ${fmt(monto)}`, 'ok');
    }

    async function depositar(montoRaw) {
      const monto = Number(montoRaw);
      if (!montoRaw || Number.isNaN(monto)) {
        toast('Ingresa un monto numérico válido.', 'err');
        return;
      }
      const { ok, data } = await api('/api/depositar', {
        numero_cuenta: sesion.cuenta,
        monto,
      });
      if (!ok) {
        document.getElementById('opResTitle').textContent = '⛔ Depósito rechazado por regla bancaria';
        document.getElementById('opResMsg').textContent = data.error;
        document.getElementById('dispenserVisual').classList.add('hidden');
        toast(data.error, 'err');
        return;
      }
      document.getElementById('inpDeposito').value = '';
      renderDash(data.cuenta);
      document.getElementById('opResTitle').textContent = `✓ Depósito acreditado por ${fmt(monto)} · Folio ${data.folio}`;
      document.getElementById('opResMsg').textContent = `Tu saldo actualizado es ${fmt(data.cuenta.saldo)} MXN.`;
      document.getElementById('dispenserVisual').classList.add('hidden');
      toast(`Depósito de ${fmt(monto)} acreditado`, 'ok');
    }

    function abrirUltimoComprobante() {
      if (!sesion.datos) return;
      if (!sesion.datos.movimientos.length) {
        // Sin operaciones: se explica en pantalla (no solo con un aviso pasajero)
        cambiarTab('resumen');
        document.getElementById('opResTitle').textContent = '🧾 Aún no hay comprobantes';
        document.getElementById('opResMsg').textContent = 'Realiza un retiro o un depósito y se generará tu comprobante con folio para verlo o imprimirlo.';
        document.getElementById('dispenserVisual').classList.add('hidden');
        document.getElementById('opResultCard').scrollIntoView({ behavior: 'smooth', block: 'center' });
        toast('Aún no hay operaciones para generar comprobante.', 'err');
        return;
      }
      mostrarModalTicket(sesion.datos.movimientos[0]);
    }

    function abrirComprobantePorFolio(folio) {
      const mov = sesion.datos.movimientos.find(m => m.folio === folio);
      if (mov) mostrarModalTicket(mov);
    }

    function mostrarModalTicket(m) {
      const billetesTxt = m.billetes
        ? Object.entries(m.billetes).sort((a,b)=>b[0]-a[0]).map(([d,c])=>`${c} × $${d}`).join(' · ')
        : 'No aplica (depósito)';
      document.getElementById('rcBody').innerHTML = `
        <div class="rc-status">✓ OPERACIÓN EXITOSA</div>
        <div class="rc-row"><span>Folio</span><span>${esc(m.folio)}</span></div>
        <div class="rc-row"><span>Fecha y hora</span><span>${esc(m.fecha)} ${esc(m.hora)}</span></div>
        <div class="rc-row"><span>Titular</span><span>${esc(sesion.datos.titular)}</span></div>
        <div class="rc-row"><span>Cuenta</span><span>${esc(sesion.datos.numero_cuenta)}</span></div>
        <div class="rc-row"><span>Operación</span><span>${m.tipo === 'retiro' ? 'RETIRO' : 'DEPÓSITO'}</span></div>
        <div class="rc-row"><span>Billetes</span><span>${esc(billetesTxt)}</span></div>
        <div class="rc-row"><span>Monto</span><span>${fmt(m.monto)} MXN</span></div>
        <div class="rc-row rc-total"><span>Saldo resultante</span><span>${fmt(m.saldo_posterior)} MXN</span></div>
      `;
      document.getElementById('modalReceipt').classList.remove('hidden');
    }

    function cerrarComprobante() {
      document.getElementById('modalReceipt').classList.add('hidden');
    }

    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') cerrarComprobante(); });

    async function cerrarSesion() {
      sesion = { cuenta: null, nip: null, datos: null };
      document.getElementById('viewDash').classList.add('hidden');
      document.getElementById('btnSalirTop').classList.add('hidden');
      document.getElementById('viewLogin').classList.remove('hidden');
      clearNip();
      setLoginBanner('Tu sesión finalizó de forma segura. Retira tu tarjeta.', 'info');
      await cargarCuentasDemo();
    }

    async function reiniciarDemo() {
      if (!confirm('¿Reiniciar la demo? Se restablecerán saldos, historial, límites diarios y bloqueos.')) return;
      await api('/api/reiniciar', {});
      await cerrarSesion();
      setLoginBanner('Demo restablecida: saldos, límites diarios y bloqueos reiniciados.', 'ok');
      toast('Demo reiniciada correctamente', 'ok');
    }

    cargarCuentasDemo();
  </script>
</body>
</html>
"""


class ManejadorCajero(BaseHTTPRequestHandler):
    """Manejador HTTP para la aplicación bancaria web y API JSON."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _enviar_json(self, estado: int, payload: Dict[str, Any]) -> None:
        cuerpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _leer_json(self) -> Dict[str, Any]:
        """Lee el cuerpo JSON; lanza ValueError si no es un objeto JSON válido."""
        try:
            largo = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Encabezado Content-Length inválido.") from None
        if largo <= 0:
            return {}
        if largo > 10_000:
            raise ValueError("Solicitud demasiado grande.")
        try:
            body = json.loads(self.rfile.read(largo).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ValueError("JSON inválido.") from None
        if not isinstance(body, dict):
            raise ValueError("El cuerpo de la solicitud debe ser un objeto JSON.")
        return body

    def do_GET(self) -> None:
        ruta = self.path.split("?", 1)[0]
        if ruta in ("/", "/index.html"):
            cuerpo = HTML_APP.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
            return

        if ruta == "/health":
            self._enviar_json(HTTPStatus.OK, {"ok": True})
            return

        if ruta == "/api/cuentas":
            with _LOCK:
                self._enviar_json(HTTPStatus.OK, {"cuentas": _resumen_cuentas()})
            return

        self._enviar_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})

    def do_POST(self) -> None:
        try:
            body = self._leer_json()
        except ValueError as exc:
            self._enviar_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        try:
            with _LOCK:
                self._despachar_post(self.path.split("?", 1)[0], body)
        except Exception:  # noqa: BLE001 - la API nunca debe cerrar la conexión sin responder
            self._enviar_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Error interno del cajero. Intenta de nuevo."},
            )

    def _despachar_post(self, ruta: str, body: Dict[str, Any]) -> None:
        global _CAJERO, _FOLIOS

        if ruta == "/api/reiniciar":
            _CAJERO = _nuevo_cajero()
            _FOLIOS = {}
            self._enviar_json(HTTPStatus.OK, {"ok": True, "cuentas": _resumen_cuentas()})
            return

        num = str(body.get("numero_cuenta", "")).strip()

        if ruta == "/api/login":
            nip = str(body.get("nip", "")).strip()
            if num not in _CAJERO.cuentas:
                self._enviar_json(HTTPStatus.NOT_FOUND, {"error": f"La cuenta «{num}» no existe en NOVA BANCO."})
                return
            if not (nip.isascii() and nip.isdigit() and len(nip) == 4):
                self._enviar_json(HTTPStatus.BAD_REQUEST, {"error": "El NIP debe tener 4 dígitos."})
                return
            try:
                _CAJERO.cuentas[num].verificar_nip(nip)
            except (PinInvalidoError, CuentaBloqueadaError) as exc:
                self._enviar_json(HTTPStatus.UNAUTHORIZED, {"error": str(exc)})
                return
            self._enviar_json(HTTPStatus.OK, {"cuenta": _estado_cuenta(num)})
            return

        if ruta == "/api/retirar":
            nip = str(body.get("nip", "")).strip()
            try:
                monto = _parsear_monto(body.get("monto"))
                billetes = _CAJERO.retirar_efectivo(num, nip, monto, fecha_operacion=date.today())
            except (CajeroError, ValueError, KeyError) as exc:
                self._enviar_json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": _mensaje_error(exc)})
                return
            idx = len(_CAJERO.transacciones) - 1
            folio = _generar_folio()
            billetes_txt = {str(k): v for k, v in billetes.items()}
            _FOLIOS[idx] = {
                "folio": folio,
                "hora": datetime.now().strftime("%H:%M:%S"),
                "billetes": billetes_txt,
                "saldo_posterior": _CAJERO.cuentas[num].saldo,
            }
            self._enviar_json(
                HTTPStatus.OK,
                {"folio": folio, "billetes": billetes_txt, "cuenta": _estado_cuenta(num)},
            )
            return

        if ruta == "/api/depositar":
            try:
                monto = _parsear_monto(body.get("monto"))
                nuevo_saldo = _CAJERO.depositar_efectivo(num, monto, fecha_operacion=date.today())
            except (CajeroError, ValueError, KeyError) as exc:
                self._enviar_json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": _mensaje_error(exc)})
                return
            idx = len(_CAJERO.transacciones) - 1
            folio = _generar_folio()
            _FOLIOS[idx] = {
                "folio": folio,
                "hora": datetime.now().strftime("%H:%M:%S"),
                "billetes": None,
                "saldo_posterior": nuevo_saldo,
            }
            self._enviar_json(HTTPStatus.OK, {"folio": folio, "cuenta": _estado_cuenta(num)})
            return

        self._enviar_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})


def iniciar_servidor(puerto: int = 8000) -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    servidor = ThreadingHTTPServer((host, puerto), ManejadorCajero)
    print(f"NOVA BANCO (Web) corriendo en http://{host}:{puerto}")
    print("Presiona Ctrl+C para detener el servidor.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    puerto_env = int(os.environ.get("PORT", "8000"))
    iniciar_servidor(puerto_env)
