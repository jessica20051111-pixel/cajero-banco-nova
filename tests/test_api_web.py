"""Pruebas de la API web (servidor real en un puerto libre, solo biblioteca estándar)."""

import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

import app_web


@pytest.fixture(autouse=True)
def servidor():
    app_web._CAJERO = app_web._nuevo_cajero()
    app_web._FOLIOS = {}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), app_web.ManejadorCajero)
    hilo = threading.Thread(target=lambda: srv.serve_forever(poll_interval=0.01), daemon=True)
    hilo.start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def _post(puerto, ruta, cuerpo):
    con = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
    datos = cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo)
    con.request("POST", ruta, body=datos.encode("utf-8"), headers={"Content-Type": "application/json"})
    resp = con.getresponse()
    return resp.status, json.loads(resp.read().decode("utf-8"))


def _get(puerto, ruta):
    con = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
    con.request("GET", ruta)
    resp = con.getresponse()
    return resp.status, resp.read().decode("utf-8")


def test_pagina_principal_se_sirve(servidor):
    estado, html = _get(servidor, "/")
    assert estado == 200 and "NOVA BANCO" in html


def test_login_correcto(servidor):
    estado, datos = _post(servidor, "/api/login", {"numero_cuenta": "2026-1214", "nip": "1214"})
    assert estado == 200
    assert datos["cuenta"]["titular"] == "Jessica Toribio"


def test_login_nip_con_formato_invalido_no_cuenta_como_intento(servidor):
    estado, datos = _post(servidor, "/api/login", {"numero_cuenta": "2026-1214", "nip": "12"})
    assert estado == 400
    assert app_web._CAJERO.cuentas["2026-1214"].intentos_fallidos == 0


def test_tres_nip_incorrectos_bloquean_por_api(servidor):
    for _ in range(3):
        estado, _ = _post(servidor, "/api/login", {"numero_cuenta": "5555-1111", "nip": "0000"})
        assert estado == 401
    assert app_web._CAJERO.cuentas["5555-1111"].estado.value == "bloqueada"


def test_retiro_exitoso_devuelve_folio_y_billetes(servidor):
    estado, datos = _post(servidor, "/api/retirar", {"numero_cuenta": "2026-1214", "nip": "1214", "monto": 1700})
    assert estado == 200
    assert datos["billetes"] == {"500": 3, "200": 1}
    assert datos["folio"].startswith("NB-")
    assert datos["cuenta"]["saldo"] == 13300.0


@pytest.mark.parametrize("monto", [None, "inf", "nan", "abc", True, [], {}])
def test_retiro_con_monto_malformado_responde_422_en_espanol(servidor, monto):
    estado, datos = _post(servidor, "/api/retirar", {"numero_cuenta": "2026-1214", "nip": "1214", "monto": monto})
    assert estado == 422
    assert datos["error"] == "Ingresa un monto numérico válido."


def test_deposito_con_monto_nulo_responde_422(servidor):
    estado, _ = _post(servidor, "/api/depositar", {"numero_cuenta": "2026-1214", "monto": None})
    assert estado == 422


@pytest.mark.parametrize("cuerpo", ["[1, 2]", "no es json", '"texto"'])
def test_cuerpo_invalido_responde_400(servidor, cuerpo):
    estado, datos = _post(servidor, "/api/retirar", cuerpo)
    assert estado == 400 and "error" in datos


def test_cuenta_inexistente_mensaje_limpio(servidor):
    estado, datos = _post(servidor, "/api/retirar", {"numero_cuenta": "0000-0000", "nip": "1111", "monto": 100})
    assert estado == 422
    assert datos["error"] == "La cuenta 0000-0000 no existe."


def test_deposito_a_cuenta_bloqueada_rechazado(servidor):
    for _ in range(3):
        _post(servidor, "/api/login", {"numero_cuenta": "8765-4321", "nip": "0000"})
    estado, datos = _post(servidor, "/api/depositar", {"numero_cuenta": "8765-4321", "monto": 100})
    assert estado == 422 and "bloqueada" in datos["error"]


def test_reiniciar_restablece_saldos_y_bloqueos(servidor):
    _post(servidor, "/api/retirar", {"numero_cuenta": "2026-1214", "nip": "1214", "monto": 500})
    _post(servidor, "/api/reiniciar", {})
    assert app_web._CAJERO.cuentas["2026-1214"].saldo == 15000.0
    assert app_web._CAJERO.transacciones == []
